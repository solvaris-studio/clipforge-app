# utils/shared/problem_report.py
#
# 28.12.2026 (2.5): דוח תקלה - טקסט אחד עם גרסאות, תוצאות האבחון, ריצות שנכשלו וסוף קובצי הלוג, לצרף ל-issue. שום דבר לא
# נשלח: המשתמש רואה את הטקסט במסך, ומחליט אם לשמור ולצרף.
#
# scrub() מוציא מהטקסט סודות ופרטים אישיים. הוא מעדיף להסתיר יותר מדי: מנתיב נשאר רק שם הקובץ (או הנתיב בתוך תיקיות
# ClipForge), ומכתובת - בלי מה שאחרי ה-"?".
import getpass
import glob
import os
import platform
import re
import socket
import subprocess
import sys
import time
from typing import Dict, Iterable, List, Tuple

from utils.shared import data_paths
from utils.shared.data_dir import DATA_DIR
from utils.shared.ffmpeg_locator import get_ffmpeg_exe
from utils.shared.subprocess_flags import NO_WINDOW_FLAGS
from utils.shared.version import APP_VERSION

APP_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LOG_LINES = 150
LOG_MAX_AGE_DAYS = 14
LOG_READ_BYTES = 200_000
MAX_LINE = 600

_SEP = r"(?:\\+|/+)"
_PATTERNS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"https?://[^\s\"'<>]*(?:webhook|hooks)[^\s\"'<>]*", re.I), "<webhook>"),
    (re.compile(r"(https?://)[^\s/@\"']+@"), r"\1<login>@"),
    (re.compile(r"((?:https?:/)?/[\w./%:~-]*)\?[^\s\"'<>]+"), r"\1?<query>"),
    (re.compile(r"\b(bearer|basic)\s+[\w.~+/=-]{8,}", re.I), r"\1 <secret>"),
    (re.compile(r"(?i)([\w-]*(?:token|secret|passw(?:or)?d|passphrase|api[_-]?key|authorization|cookie|client[_-]?id)[\w-]*[\"']?\s*[:=]\s*[\"']?)[^\s\"',;}]+"),
     r"\1<secret>"),
    (re.compile(r"\bAIza[\w-]{20,}|\bya29\.[\w-]+|\b1//[\w-]{20,}|\bgh[pousr]_\w{20,}|\bGOCSPX-[\w-]+"), "<secret>"),
    (re.compile(r"\b[\w-]{23,28}\.[\w-]{6}\.[\w-]{27,}"), "<secret>"),                       # טוקן של בוט Discord
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "<email>"),
    (re.compile(r"\b(?!127\.0\.0\.1\b)(?:\d{1,3}\.){3}\d{1,3}\b"), "<ip>"),
    (re.compile(r"\b\d{17,20}\b"), "<id>"),                                                   # מזהה ערוץ או משתמש ב-Discord
    (re.compile(r"(?<![\w/\\.-])(?=[\w+/=-]*\d)(?=[\w+/=-]*[A-Za-z])[\w+/=-]{32,}"), "<secret>"),
]
_PATH_RE = re.compile(rf"(?:\b[A-Za-z]:|(?<![\w:\\/])\\\\+[^\\/\s\"'<>|*?:]+){_SEP}(?:[^\\/\n\r\"'<>|*?:]+{_SEP})*([^\\/\s\"'<>|*?:,;)\]]*)")
_FILE_NAME = re.compile(r".+\.\w{1,5}$")


def _known_secrets() -> List[str]:
    from utils.shared.secrets_vault import SECRET_KEYS, get_secret
    values: List[str] = []
    for name in SECRET_KEYS:
        try:
            values.append(get_secret(name) or "")
        except Exception:   # noqa: BLE001 - כספת לא זמינה: נשארות התבניות
            pass
    try:
        with open(data_paths.path(data_paths.WEB_TOKEN), encoding="utf-8") as f:
            values.append(f.read().strip())
    except OSError:
        pass
    return [v for v in values if len(v) >= 6]


def _own_folders() -> Dict[str, str]:
    from utils.shared.workspace_dir import WORKSPACE_DIR
    return {DATA_DIR: "<data>", WORKSPACE_DIR: "<workspace>", APP_DIR: "<app>"}


def scrub(text: str, secrets: Iterable[str] = (), folders: Dict[str, str] = {}, names: Iterable[str] = ()) -> str:   # noqa: B006 - לא משתנה
    for value in sorted(set(secrets), key=len, reverse=True):
        text = text.replace(value, "<secret>")
    # התיקיות שלנו לפני הכלל הכללי: מה שבתוכן עוזר להבין תקלה. ארוכה קודם - data/ יכולה לשבת בתוך האפליקציה
    for folder, label in sorted(folders.items(), key=lambda item: -len(item[0])):
        parts = [re.escape(p) for p in re.split(r"[\\/]+", folder) if p]
        text = re.sub(_SEP.join(parts) + r"(?![\w.-])", lambda _m, label=label: label, text, flags=re.I)
    for pattern, replacement in _PATTERNS[:4]:
        text = pattern.sub(replacement, text)
    text = _PATH_RE.sub(lambda m: "<folder>" + ("\\" + m.group(1) if _FILE_NAME.match(m.group(1)) else ""), text)
    for pattern, replacement in _PATTERNS[4:]:
        text = pattern.sub(replacement, text)
    for name in sorted(names, key=len, reverse=True):
        if len(name) >= 3:
            text = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", "<user>", text, flags=re.I)
    return text


def _names() -> List[str]:
    found = [os.path.basename(os.path.expanduser("~"))]
    for read in (getpass.getuser, socket.gethostname):
        try:
            found.append(read())
        except Exception:   # noqa: BLE001
            pass
    return found


def _first_line(cmd: List[str]) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10, creationflags=NO_WINDOW_FLAGS)
        return (out.stdout.strip().splitlines() or ["?"])[0]
    except (OSError, subprocess.SubprocessError):
        return "not found"


def _log_tail(path: str) -> str:
    with open(path, "rb") as f:
        f.seek(max(0, os.path.getsize(path) - LOG_READ_BYTES))
        text = f.read().decode("utf-8", errors="replace")
    return "\n".join(line[:MAX_LINE] for line in text.splitlines()[-LOG_LINES:])


def _logs() -> List[Tuple[str, str]]:
    found = []
    for path in sorted(glob.glob(os.path.join(glob.escape(data_paths.path(data_paths.LOGS)), "*.log"))):
        try:
            if time.time() - os.path.getmtime(path) < LOG_MAX_AGE_DAYS * 86400 and os.path.getsize(path):
                found.append((os.path.basename(path), _log_tail(path)))
        except OSError:
            continue
    return found


def _failed_runs() -> str:
    from utils.shared import job_history
    try:
        rows = [r for r in job_history.get_recent_jobs(limit=50) if r[1] != "success"][:10]
    except Exception as e:   # noqa: BLE001 - גם DB פגום הוא חלק מהדוח
        return f"not readable: {e}"
    return "\n".join(f"{r[2]}  {os.path.basename(str(r[0]))}  {r[1]}" for r in rows) or "none"


def build() -> str:
    from utils.shared.diagnostics import run_diagnostics
    system = "\n".join((
        f"ClipForge {APP_VERSION}",
        f"Installed as: {'portable package' if os.path.exists(os.path.join(APP_DIR, 'portable.json')) else 'source code'}",
        f"Windows: {platform.platform()}",
        f"Python: {sys.version.split()[0]}",
        f"FFmpeg: {_first_line([get_ffmpeg_exe(), '-version'])}",
        f"GPU: {_first_line(['nvidia-smi', '--query-gpu=name,driver_version', '--format=csv,noheader'])}",
    ))
    checks = "\n".join(f"[{'ok' if ok else 'PROBLEM'}] {name}: {detail}" for name, ok, detail in run_diagnostics())
    sections = [("System", system), ("Checks", checks), ("Runs that failed", _failed_runs())]
    sections += [(f"Log: {name} (last {LOG_LINES} lines)", tail) for name, tail in _logs()]
    text = "\n\n".join(f"===== {title} =====\n{content}" for title, content in sections) + "\n"
    return scrub(text, _known_secrets(), _own_folders(), _names())
