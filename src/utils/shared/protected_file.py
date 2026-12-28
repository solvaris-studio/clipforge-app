# utils/shared/protected_file.py
#
# 28.12.2026 (2.5): קבצים שהם מפתח לחשבון (הטוקן של YouTube, העוגיות של TikTok) נשמרים מוצפנים ב-DPAPI של Windows, ולא
# כטקסט גלוי. רק אותו משתמש באותו מחשב יכול לפתוח אותם: קובץ שהועתק למחשב אחר, לגיבוי או לדיסק משותף חסר ערך שם.
# זה לא מגן מפני תוכנה שכבר רצה בחשבון של המשתמש.
#
# הקובץ נשאר באותו שם ובאותו מקום, עטוף ב-JSON קטן. קובץ גלוי (מגרסה קודמת, או שהמשתמש שם בעצמו) נקרא כרגיל ומוצפן
# במקום. חזרה לטקסט גלוי (למשל כדי לחזור ל-2.0.1): CLIPFORGE_PLAIN_SECRETS=1, או unprotect().
import base64
import ctypes
import json
import os
import sys
import tempfile
from contextlib import contextmanager
from typing import Iterator

from utils.shared.atomic_write import replace_file

PLAIN_ENV = "CLIPFORGE_PLAIN_SECRETS"
_MARK = "clipforge_protected"
_UI_FORBIDDEN = 0x1


class ProtectedFileError(OSError):
    """הקובץ מוצפן ואי אפשר לפתוח אותו כאן (משתמש אחר, מחשב אחר, או קובץ פגום)."""


class _Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.POINTER(ctypes.c_char))]


def _dpapi(name: str, data: bytes) -> bytes:
    if sys.platform != "win32":
        raise ProtectedFileError("DPAPI is only available on Windows")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    buffer = ctypes.create_string_buffer(data, len(data))
    source, target = _Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), _Blob()
    if not getattr(crypt32, name)(ctypes.byref(source), None, None, None, None, _UI_FORBIDDEN, ctypes.byref(target)):
        raise ProtectedFileError(ctypes.get_last_error(), "Windows could not open the protected file")
    try:
        return ctypes.string_at(target.data, target.size)
    finally:
        kernel32.LocalFree(target.data)


def _wants_plain() -> bool:
    return sys.platform != "win32" or os.environ.get(PLAIN_ENV, "").strip().lower() in ("1", "true", "yes")


def _wrapped(raw: bytes) -> str:
    """התוכן המוצפן שבתוך העטיפה, או "" כשזה קובץ גלוי."""
    if _MARK.encode() not in raw[:200]:
        return ""
    try:
        data = json.loads(raw)
    except ValueError:
        return ""
    return str(data.get("data") or "") if isinstance(data, dict) and data.get(_MARK) else ""


def _replace(path: str, raw: bytes) -> None:
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".", prefix=os.path.basename(path) + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
        replace_file(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def is_protected(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            return bool(_wrapped(f.read()))
    except OSError:
        return False


def write_text(path: str, text: str) -> None:
    raw = text.encode("utf-8")
    if not _wants_plain():
        sealed = base64.b64encode(_dpapi("CryptProtectData", raw)).decode("ascii")
        raw = json.dumps({_MARK: 1, "note": "Encrypted by Windows for this user only (DPAPI).", "data": sealed}).encode("utf-8")
    _replace(path, raw)


def read_text(path: str) -> str:
    """התוכן הגלוי. קובץ שנשמר בצורה האחרת (גלוי, או מוצפן כש-CLIPFORGE_PLAIN_SECRETS פעיל) מומר במקום."""
    with open(path, "rb") as f:
        raw = f.read()
    sealed = _wrapped(raw)
    try:
        text = (_dpapi("CryptUnprotectData", base64.b64decode(sealed)) if sealed else raw).decode("utf-8-sig")
    except ValueError as e:
        raise ProtectedFileError(f"unreadable protected file: {e}") from e
    if bool(sealed) == _wants_plain():
        try:
            write_text(path, text)
            from utils.shared import install_files
            install_files.sync_default()   # גם העותק ב-data/ (חבילה מותקנת) מתחלף
        except OSError:
            pass                           # קובץ נעול או לקריאה בלבד - ממשיכים איתו כמו שהוא
    return text


def unprotect(path: str) -> bool:
    """מחזיר את הקובץ לטקסט גלוי. False כשהוא כבר גלוי."""
    with open(path, "rb") as f:
        sealed = _wrapped(f.read())
    if not sealed:
        return False
    _replace(path, _dpapi("CryptUnprotectData", base64.b64decode(sealed)))
    return True


@contextmanager
def plain_copy(path: str) -> Iterator[str]:
    """קובץ זמני גלוי לתוכנה חיצונית שקוראת מהדיסק, בתיקייה הזמנית של המשתמש. נמחק ביציאה."""
    text = read_text(path)
    fd, tmp = tempfile.mkstemp(prefix="clipforge_", suffix=os.path.splitext(path)[1])
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        yield tmp
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
