# utils/shared/auto_backup.py
#
# 28.12.2026 (2.5): הגיבוי היומי של ההגדרות וה-DB. עד 2.0.1 הוא ישב ב-cogs/scheduler_cog.py, ולכן מי שלא מפעיל את בוט
# Discord לא היה מגובה בכלל, ולא הייתה דרך לשחזר. עכשיו גם הסטודיו וגם הבוט קוראים ל-run_if_due() - מי שמגיע ראשון ביום מגבה.
#
# כל גיבוי הוא שני קבצים באותו תאריך: ה-DB (‏sqlite backup API - עקבי גם כשהוא פתוח לכתיבה) ו-zip של שאר data/. כל קובץ נכתב
# לשם זמני, נפתח ונבדק, ורק אז מקבל את שמו - קובץ חלקי לא נראה כמו גיבוי ולא דוחק גיבוי תקין.
# לא נכנסים: הגיבויים עצמם, לוגים, מטמון, וקבצים שהם מפתח כניסה (הטוקן, מפתח ה-TLS, מכשירים מצומדים) - ה-zip גלוי, והיעד יכול
# להיות כונן נייד. היעד נבחר במסך ההגדרות; כשהוא לא זמין הגיבוי נכשל עם הסבר, ולא נכתב בשקט למקום אחר.
import datetime
import glob
import json
import os
import re
import sqlite3
import tempfile
import time
import zipfile
from contextlib import closing
from typing import Any, Callable, Dict, List, Optional

from utils.shared import data_paths
from utils.shared.data_dir import DATA_DIR
from utils.shared.file_lock import file_lock

try:
    import psutil
except ImportError:
    psutil = None   # type: ignore[assignment]

KEEP = 7
KEEP_BEFORE_RESTORE = 3
RETRY_AFTER_SECONDS = 60 * 60          # אחרי כישלון (כונן לא מחובר) - לא לנסות בכל סיבוב
RUNNING_LIMIT_SECONDS = 30 * 60        # גיבוי "רץ" שישן מזה נקטע
BEFORE_RESTORE = "before_restore"
DB_STEM = os.path.splitext(data_paths.BOT_DB)[0]
SNAPSHOT_STEM = "data_snapshot"
_DATE = r"\d{4}-\d{2}-\d{2}"
_ID_RE = re.compile(rf"(?:{BEFORE_RESTORE}/)?{_DATE}(?:_\d{{6}})?")
_LOGIN_FILES = frozenset((data_paths.WEB_TOKEN, data_paths.TLS_CERT, data_paths.TLS_KEY, data_paths.PAIRED_DEVICES))
_SKIP_DIRS = data_paths.BACKUP_SKIP_DIRS | {data_paths.DATAVIZ_CACHE}
_SKIP_AT_ROOT = "cache"   # תיקיית המטמון של data/ עצמה (data_paths.FOLDERS)


class BackupError(Exception):
    """הודעה שמוצגת למשתמש כמו שהיא."""


# ---------- הגדרות ומצב ----------
def _read(name: str, data_dir: str) -> Dict[str, Any]:
    try:
        with open(data_paths.path(name, data_dir), encoding="utf-8") as f:
            value = json.load(f)
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(name: str, value: Dict[str, Any], data_dir: str) -> None:
    target = data_paths.path(name, data_dir)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    tmp = f"{target}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
    os.replace(tmp, target)


def _lock(data_dir: str):
    return file_lock(data_paths.path(data_paths.BACKUP_STATE, data_dir) + ".lock")


def default_folder(data_dir: str = DATA_DIR) -> str:
    return data_paths.path(data_paths.BACKUPS, data_dir)


def load_settings(data_dir: str = DATA_DIR) -> Dict[str, Any]:
    raw = _read(data_paths.BACKUP_SETTINGS, data_dir)
    return {"enabled": raw.get("enabled") is not False, "folder": str(raw.get("folder") or "")}


def save_settings(enabled: bool, folder: str, data_dir: str = DATA_DIR) -> Dict[str, Any]:
    folder = str(folder or "").strip()
    if folder:
        if not os.path.isabs(folder) or not os.path.isdir(folder):
            raise BackupError("התיקייה לא קיימת. בחר תיקייה קיימת.")
        _check_writable(folder)
        folder = os.path.abspath(folder)
    _write(data_paths.BACKUP_SETTINGS, {"enabled": bool(enabled), "folder": folder}, data_dir)
    return load_settings(data_dir)


def _check_writable(folder: str) -> None:
    try:
        fd, probe = tempfile.mkstemp(prefix=".clipforge_", dir=folder)
        os.close(fd)
        os.remove(probe)
    except OSError as e:
        raise BackupError("אי אפשר לכתוב לתיקייה הזאת. בחר תיקייה אחרת.") from e


def same_drive(folder: str, data_dir: str = DATA_DIR) -> bool:
    """גיבוי על אותו כונן לא עוזר כשהכונן מתקלקל. לא ידוע = לא מזהירים."""
    try:
        return os.stat(folder or data_dir).st_dev == os.stat(data_dir).st_dev
    except OSError:
        return False


# ---------- יצירה ----------
def _check_db(path: str) -> None:
    try:
        with closing(sqlite3.connect(path)) as conn:
            result = conn.execute("PRAGMA integrity_check").fetchone()
    except sqlite3.Error as e:
        raise BackupError("קובץ הגיבוי של מסד הנתונים פגום.") from e
    if not result or result[0] != "ok":
        raise BackupError("קובץ הגיבוי של מסד הנתונים פגום.")


def _check_zip(path: str) -> None:
    try:
        with zipfile.ZipFile(path) as zf:
            broken = zf.testzip()
    except (OSError, zipfile.BadZipFile, EOFError) as e:
        raise BackupError("קובץ הגיבוי של ההגדרות פגום.") from e
    if broken:
        raise BackupError("קובץ הגיבוי של ההגדרות פגום.")


def _create(dest: str, write: Callable[[str], Any], check: Callable[[str], None]) -> Any:
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = f"{dest}.{os.getpid()}.tmp"
    try:
        result = write(tmp)
        check(tmp)
        os.replace(tmp, dest)
        return result
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _trim(folder: str, stem: str, ext: str, keep: int) -> None:
    """רק קבצים עם תאריך בשם - עותק ששמת שם ביד לא נמחק."""
    ours = re.compile(rf"{re.escape(stem)}_{_DATE}(?:_\d{{6}})?{re.escape(ext)}")
    names = sorted(os.path.basename(p) for p in glob.glob(os.path.join(glob.escape(folder), f"{stem}_*{ext}")))
    for name in [n for n in names if ours.fullmatch(n)][:-keep]:
        try:
            os.remove(os.path.join(folder, name))
        except OSError:
            pass


def _copy_db(src: str, dest: str) -> None:
    with closing(sqlite3.connect(src, timeout=30)) as source, closing(sqlite3.connect(dest, timeout=30)) as target:
        source.backup(target)


def backup_database(db_path: str, folder: str, stamp: Optional[str] = None, keep: int = KEEP) -> Optional[str]:
    if not os.path.exists(db_path):
        return None
    dest = os.path.join(folder, f"{DB_STEM}_{stamp or datetime.date.today().isoformat()}.db")
    _create(dest, lambda tmp: _copy_db(db_path, tmp), _check_db)
    _trim(folder, DB_STEM, ".db", keep)
    return dest


def _wanted(name: str) -> bool:
    return not (name in data_paths.BACKUP_SKIP_FILES or name in _LOGIN_FILES or name == data_paths.BACKUP_STATE or name.endswith((".lock", ".tmp"))
                or name.startswith(data_paths.BOT_DB + "-"))   # -wal/-shm של ה-DB: בשחזור הם היו מקלקלים אותו


def backup_data(data_dir: str, folder: str, stamp: Optional[str] = None, keep: int = KEEP) -> List[str]:
    """zip של data/ בלי ה-DB. מחזיר קבצים שלא נקראו (פתוחים בתוכנה אחרת)."""
    if not os.path.isdir(data_dir):
        return []
    skipped: List[str] = []
    inside = os.path.normcase(os.path.realpath(folder))

    def write(tmp: str) -> None:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as zf:
            for root, dirs, files in os.walk(data_dir):
                # גם יעד שנבחר בתוך data/ - אחרת כל גיבוי כולל את הקודמים
                dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not (d == _SKIP_AT_ROOT and root == data_dir)
                           and os.path.normcase(os.path.realpath(os.path.join(root, d))) != inside]
                for name in filter(_wanted, files):
                    full = os.path.join(root, name)
                    try:
                        with open(full, "rb") as f:
                            data = f.read()
                        info = zipfile.ZipInfo.from_file(full, os.path.relpath(full, data_dir), strict_timestamps=False)
                    except OSError:
                        skipped.append(os.path.relpath(full, data_dir))
                        continue
                    zf.writestr(info, data, zipfile.ZIP_DEFLATED)

    _create(os.path.join(folder, f"{SNAPSHOT_STEM}_{stamp or datetime.date.today().isoformat()}.zip"), write, _check_zip)
    _trim(folder, SNAPSHOT_STEM, ".zip", keep)
    return skipped


def last_ok(data_dir: str = DATA_DIR) -> Optional[str]:
    return _read(data_paths.BACKUP_STATE, data_dir).get("last_ok")


def _claim(data_dir: str) -> bool:
    """רק תהליך אחד מגבה (הסטודיו והבוט יכולים לרוץ יחד)."""
    with _lock(data_dir):
        state = _read(data_paths.BACKUP_STATE, data_dir)
        pid, since = state.get("running_pid"), state.get("running_since") or 0
        if pid and time.time() - since < RUNNING_LIMIT_SECONDS and (psutil is None or psutil.pid_exists(pid)):
            return False
        _write(data_paths.BACKUP_STATE, {**state, "running_pid": os.getpid(), "running_since": time.time()}, data_dir)
        return True


def run_now(data_dir: str = DATA_DIR) -> Dict[str, Any]:
    """מגבה עכשיו. {"ok", "error", "skipped"}; ok=None כשתהליך אחר מגבה ברגע זה."""
    if not _claim(data_dir):
        return {"ok": None, "error": None, "skipped": []}
    error, skipped = None, []
    try:
        chosen = load_settings(data_dir)["folder"]
        if chosen and not os.path.isdir(chosen):
            raise BackupError(f"תיקיית הגיבוי לא זמינה: {chosen}")
        folder = chosen or default_folder(data_dir)
        backup_database(data_paths.path(data_paths.BOT_DB, data_dir), folder)
        skipped = backup_data(data_dir, folder)
    except BackupError as e:
        error = str(e)
    except (OSError, sqlite3.Error, zipfile.LargeZipFile) as e:
        error = f"הגיבוי נכשל: {e}"
    finally:
        with _lock(data_dir):
            state = _read(data_paths.BACKUP_STATE, data_dir)
            done = {"last_try": time.time(), "last_error": error, "skipped": skipped, "running_pid": None, "running_since": None}
            if error is None:
                done["last_ok"] = datetime.datetime.now().isoformat(timespec="seconds")
            _write(data_paths.BACKUP_STATE, {**state, **done}, data_dir)
    return {"ok": error is None, "error": error, "skipped": skipped}


def is_due(data_dir: str = DATA_DIR) -> bool:
    if not load_settings(data_dir)["enabled"]:
        return False
    state = _read(data_paths.BACKUP_STATE, data_dir)
    if str(state.get("last_ok") or "")[:10] == datetime.date.today().isoformat():
        return False
    return not (state.get("last_error") and 0 <= time.time() - (state.get("last_try") or 0) < RETRY_AFTER_SECONDS)


def run_if_due(data_dir: str = DATA_DIR) -> Optional[Dict[str, Any]]:
    """None כשאין מה לעשות: כבוי, כבר גובה היום, או שנכשל לפני פחות משעה."""
    return run_now(data_dir) if is_due(data_dir) else None


# ---------- רשימה ושחזור ----------
def _folder(data_dir: str) -> str:
    return load_settings(data_dir)["folder"] or default_folder(data_dir)


def _files_of(backup_id: str, data_dir: str) -> Dict[str, str]:
    if not _ID_RE.fullmatch(backup_id or ""):
        return {}
    folder, stamp = _folder(data_dir), backup_id
    if backup_id.startswith(BEFORE_RESTORE + "/"):
        folder, stamp = os.path.join(default_folder(data_dir), BEFORE_RESTORE), backup_id.split("/", 1)[1]
    found = {"db": os.path.join(folder, f"{DB_STEM}_{stamp}.db"), "data": os.path.join(folder, f"{SNAPSHOT_STEM}_{stamp}.zip")}
    return {kind: path for kind, path in found.items() if os.path.isfile(path)}


def database_file(backup_id: str, data_dir: str = DATA_DIR) -> Optional[str]:
    return _files_of(backup_id, data_dir).get("db")


def put_database(src: str, db_path: str) -> None:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    _copy_db(src, db_path)


def list_backups(data_dir: str = DATA_DIR) -> List[Dict[str, Any]]:
    entries = []
    for prefix, folder in (("", _folder(data_dir)), (BEFORE_RESTORE + "/", os.path.join(default_folder(data_dir), BEFORE_RESTORE))):
        stamps = set()
        for stem, ext in ((DB_STEM, "db"), (SNAPSHOT_STEM, "zip")):
            for path in glob.glob(os.path.join(glob.escape(folder), f"{stem}_*.{ext}")):
                stamps.add(os.path.basename(path)[len(stem) + 1:-len(ext) - 1])
        for stamp in stamps:
            files = _files_of(prefix + stamp, data_dir)
            if files:
                entries.append({"id": prefix + stamp, "date": stamp[:10], "before_restore": bool(prefix), "database": "db" in files,
                                "settings": "data" in files, "size_bytes": sum(os.path.getsize(p) for p in files.values()),
                                "modified_at": max(os.path.getmtime(p) for p in files.values())})
    return sorted(entries, key=lambda e: e["modified_at"], reverse=True)


def status(data_dir: str = DATA_DIR) -> Dict[str, Any]:
    settings, state = load_settings(data_dir), _read(data_paths.BACKUP_STATE, data_dir)
    return {**settings, "same_drive": same_drive(settings["folder"], data_dir), "last_ok": state.get("last_ok"),
            "last_error": state.get("last_error"), "skipped": state.get("skipped") or [], "backups": list_backups(data_dir)}


def _read_zip(path: Optional[str], data_dir: str) -> Dict[str, str]:
    """{שם בתוך ה-zip: הנתיב שאליו הוא משוחזר}, אחרי בדיקה שכולם בתוך data_dir."""
    if path is None:
        return {}
    base = os.path.realpath(data_dir)
    targets = {}
    with zipfile.ZipFile(path) as zf:
        infos = zf.infolist()
    for info in infos:
        name = data_paths.localize(info.filename, data_dir)   # גיבוי מלפני או אחרי המעבר לתיקיות לפי נושא
        if info.is_dir() or not name or not _wanted(os.path.basename(name)) or os.path.basename(name) in (
                data_paths.LAYOUT_MARKER, data_paths.BACKUP_SETTINGS):
            continue
        dest = os.path.realpath(os.path.join(base, *name.split("/")))
        if not dest.startswith(base + os.sep):
            raise BackupError("קובץ הגיבוי לא תקין: הוא מנסה לכתוב מחוץ לתיקיית הנתונים.")
        targets[info.filename] = dest
    return targets


def restore(backup_id: str, data_dir: str = DATA_DIR) -> Dict[str, Any]:
    """בודק את הגיבוי, שומר את המצב הנוכחי ב-before_restore, ורק אז משחזר. קובץ שלא היה בגיבוי נשאר כמו שהוא.
    מסד נוכחי פגום אי אפשר לגבות - הוא עובר כמו שהוא ל-backups/damaged (db_recovery)."""
    from utils.shared import db_recovery
    files = _files_of(backup_id, data_dir)
    if not files:
        raise BackupError("הגיבוי לא נמצא.")
    if "db" in files:
        _check_db(files["db"])
    if "data" in files:
        _check_zip(files["data"])
    db_path = data_paths.path(data_paths.BOT_DB, data_dir)
    safety, when = os.path.join(default_folder(data_dir), BEFORE_RESTORE), datetime.datetime.now()
    while _files_of(f"{BEFORE_RESTORE}/{when:%Y-%m-%d_%H%M%S}", data_dir):   # שני שחזורים באותה שנייה - לא לדרוס את הראשון
        when += datetime.timedelta(seconds=1)
    stamp = f"{when:%Y-%m-%d_%H%M%S}"
    targets = _read_zip(files.get("data"), data_dir)
    try:
        # +1: הגיבוי שמשחזרים ממנו יכול להיות הישן ביותר בתיקייה הזאת
        if "db" in files and db_recovery.is_damaged(db_path):
            db_recovery.set_aside(db_path, data_dir)
        elif not db_recovery.is_damaged(db_path):
            backup_database(db_path, safety, stamp, KEEP_BEFORE_RESTORE + 1)
        backup_data(data_dir, safety, stamp, KEEP_BEFORE_RESTORE + 1)
        if targets:
            with zipfile.ZipFile(files["data"]) as zf:
                for name, dest in targets.items():
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    tmp = f"{dest}.{os.getpid()}.tmp"
                    with open(tmp, "wb") as f:
                        f.write(zf.read(name))
                    os.replace(tmp, dest)
        if "db" in files:
            put_database(files["db"], db_path)
    except (OSError, sqlite3.Error) as e:
        raise BackupError(f"השחזור נעצר באמצע: {e}. המצב הקודם שמור ברשימה כ\"לפני שחזור\".") from e
    return {"restored_files": len(targets), "database": "db" in files, "before_restore": f"{BEFORE_RESTORE}/{stamp}"}
