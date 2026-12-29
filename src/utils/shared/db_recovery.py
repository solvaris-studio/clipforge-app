# utils/shared/db_recovery.py
#
# 29.12.2026: מסד נתונים פגום (הפסקת חשמל, דיסק תקול) מתוקן בהפעלה. קודם האפליקציה עלתה, אבל ההיסטוריה, ההתראות, האישורים
# והתזמונים החזירו שגיאה - וגם שחזור מגיבוי נכשל, כי הוא ניסה קודם לגבות את הקובץ הפגום.
#
# הקובץ הפגום לא נמחק: הוא עובר ל-backups/damaged, ובמקומו נכנס הגיבוי התקין האחרון. בלי גיבוי תקין מתחיל מסד חדש. קובץ
# שתהליך אחר מחזיק (הבוט רץ) נשאר במקומו - Windows לא מאפשר להעביר אותו, והתיקון מחכה להפעלה הבאה.
import datetime
import os
import sqlite3
from contextlib import closing
from typing import Any, Dict, Optional

from utils.shared import auto_backup, data_paths
from utils.shared.data_dir import DATA_DIR
from utils.shared.file_lock import file_lock

DAMAGED = "damaged"
_SIDE_FILES = ("-wal", "-shm")


def is_damaged(db_path: str) -> bool:
    """רק כש-SQLite אומר שהתוכן פגום. קובץ נעול, חסר הרשאה או לא קיים - לא."""
    if not os.path.isfile(db_path):
        return False
    try:
        with closing(sqlite3.connect(db_path, timeout=10)) as conn:
            row = conn.execute("PRAGMA quick_check(1)").fetchone()
    except sqlite3.OperationalError:
        return False
    except sqlite3.DatabaseError:
        return True
    return not row or row[0] != "ok"


def set_aside(db_path: str, data_dir: str = DATA_DIR) -> str:
    """מעביר את המסד (ואת -wal/-shm שלו) ל-backups/damaged ומחזיר את הנתיב החדש. OSError כשתהליך אחר מחזיק אותו."""
    folder = os.path.join(auto_backup.default_folder(data_dir), DAMAGED)
    os.makedirs(folder, exist_ok=True)
    when = datetime.datetime.now()
    while os.path.exists(dest := os.path.join(folder, f"{auto_backup.DB_STEM}_{when:%Y-%m-%d_%H%M%S}.db")):
        when += datetime.timedelta(seconds=1)
    os.rename(db_path, dest)
    for side in _SIDE_FILES:
        if os.path.exists(db_path + side):
            os.replace(db_path + side, dest + side)
    return dest


def _newest_good_backup(data_dir: str) -> Optional[Dict[str, Any]]:
    for entry in auto_backup.list_backups(data_dir):
        path = auto_backup.database_file(entry["id"], data_dir)
        if path and not is_damaged(path):
            return {"path": path, "date": entry["date"]}
    return None


def repair_at_start(data_dir: str = DATA_DIR) -> Optional[Dict[str, Any]]:
    """None כשאין מה לתקן. אחרת {"kept": הקובץ הפגום, "restored": תאריך הגיבוי או None}."""
    db_path = data_paths.path(data_paths.BOT_DB, data_dir)
    if not os.path.isfile(db_path):
        return None
    with file_lock(db_path + ".repair.lock"):   # הסטודיו והבוט יכולים לעלות יחד
        backup = None
        if os.path.getsize(db_path) == 0:       # התקנה חדשה, או קובץ שהתאפס - רק אז יש ממה לשחזר
            backup = _newest_good_backup(data_dir)
            if backup is None:
                return None
        elif not is_damaged(db_path):
            return None
        backup = backup or _newest_good_backup(data_dir)
        try:
            kept = set_aside(db_path, data_dir)
        except OSError as e:
            print(f"⚠️  מסד הנתונים פגום, ואי אפשר לתקן אותו כשתוכנה אחרת משתמשת בו ({e}). סגור את ClipForge ואת הבוט והפעל שוב.", flush=True)
            return None
        if backup:
            auto_backup.put_database(backup["path"], db_path)
    result = {"kept": kept, "restored": backup["date"] if backup else None}
    _tell(result, db_path)
    return result


def _tell(result: Dict[str, Any], db_path: str) -> None:
    title = "מסד הנתונים היה פגום ותוקן"
    body = (f"שוחזר הגיבוי מ-{result['restored']}. " if result["restored"] else "לא נמצא גיבוי תקין, ולכן ההיסטוריה התחילה מחדש. ") + (
        f"הקובץ הפגום נשמר: {result['kept']}")
    print(f"⚠️  {title}. {body}", flush=True)
    try:
        from utils.shared import notification_log
        notification_log.add("system", title, body, level="warn", target="globalsettings", path=db_path)
    except (OSError, sqlite3.Error) as e:
        print(f"[db_recovery] ההתראה לא נשמרה: {e}", flush=True)


def repair_quietly(data_dir: str = DATA_DIR) -> None:
    """לשורת ההפעלה: כשל בתיקון לא מונע הפעלה."""
    try:
        repair_at_start(data_dir)
    except Exception as e:
        print(f"⚠️  בדיקת מסד הנתונים נכשלה: {e}", flush=True)
