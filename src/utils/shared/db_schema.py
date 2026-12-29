# utils/shared/db_schema.py
#
# 28.12.2026 (2.5): המבנה של ה-DB המשותף במקום אחד. עד 2.0.1 כל מודול יצר את הטבלאות שלו, שלוש מהן בשניים-שלושה מקומות,
# וכל עמודה שנוספה טופלה בנפרד עם ALTER ותפיסת שגיאה.
#
# VERSION נשמר בקובץ (PRAGMA user_version). כשהוא נמוך מכאן, ensure() יוצר טבלאות ומוסיף עמודות חסרות, פעם אחת, ואחרי עותק של
# הקובץ. שינוי במבנה = עורכים את TABLES ומעלים את VERSION (tests/infra/test_db_schema.py נכשל כששוכחים). רק הוספות: עמודה עם
# ערך ברירת מחדל קבוע או בלי. גרסה ישנה של האפליקציה ממשיכה לעבוד על DB חדש יותר, ולכן לא מוחקים ולא משנים שם.
import os
import sqlite3
import threading
from contextlib import closing
from typing import Any, Dict, List, Tuple

from utils.shared import data_paths

VERSION = 1
TABLES: Dict[str, str] = {
    # היסטוריית ריצות. result_json: מה שהסקריפט הדפיס כ-"RESULT: {...}"
    "job_history": """id INTEGER PRIMARY KEY AUTOINCREMENT, script_name TEXT, status TEXT, started_at TEXT, finished_at TEXT,
        duration_seconds REAL, result_json TEXT""",
    "notifications": """id INTEGER PRIMARY KEY AUTOINCREMENT, created_at REAL NOT NULL, kind TEXT NOT NULL, level TEXT NOT NULL,
        title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '', target TEXT NOT NULL DEFAULT '', read INTEGER NOT NULL DEFAULT 0""",
    "hardware_history": "id INTEGER PRIMARY KEY AUTOINCREMENT, recorded_at TEXT, cpu REAL, ram REAL, gpu REAL, vram REAL, encoder REAL",
    # קליפים שמחכים לאישור. resolved_at: מתי אושר או נדחה (created_at - מתי הקליפ זוהה) - הסיכום היומי סופר לפיו
    "pending_approvals": """id INTEGER PRIMARY KEY AUTOINCREMENT, video_path TEXT UNIQUE, status TEXT DEFAULT 'pending',
        channel_id INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP, resolved_at TEXT""",
    # מי הפעיל מה. source: discord או web
    "audit_log": """id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, username TEXT, command TEXT, details TEXT,
        timestamp TEXT DEFAULT CURRENT_TIMESTAMP, source TEXT DEFAULT 'discord'""",
    "discord_outbox": """id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT NOT NULL, message TEXT DEFAULT '', channel_id INTEGER,
        status TEXT DEFAULT 'pending', attempts INTEGER DEFAULT 0, error TEXT, created_at TEXT, sent_at TEXT, next_try_at TEXT""",
    "discord_share_settings": "key TEXT PRIMARY KEY, value TEXT",
    "rss_feeds": "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, url TEXT, channel_id INTEGER",
    "steam_games": "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, app_id TEXT, channel_id INTEGER",
    # כתבות שכבר פורסמו - בקובץ ולא בזיכרון, כדי שהפעלה מחדש של הבוט לא תפרסם אותן שוב
    "seen_rss_entries": "url TEXT PRIMARY KEY, seen_at TEXT DEFAULT CURRENT_TIMESTAMP",
    "voice_presence_snapshots": "id INTEGER PRIMARY KEY AUTOINCREMENT, channel_id INTEGER, user_id INTEGER, username TEXT, snapshot_at TEXT",
    "youtube_published_videos": """video_id TEXT PRIMARY KEY, clip_filename TEXT, title TEXT, uploaded_at TEXT, views INTEGER,
        likes INTEGER, comments INTEGER, stats_updated_at TEXT""",
    "youtube_thumbnail_candidates": """video_id TEXT NOT NULL, candidate_index INTEGER NOT NULL, image_path TEXT NOT NULL,
        PRIMARY KEY (video_id, candidate_index)""",
    "youtube_thumbnail_history": """id INTEGER PRIMARY KEY AUTOINCREMENT, video_id TEXT NOT NULL, candidate_index INTEGER, set_at TEXT,
        views_at_switch INTEGER""",
    # זמן משחק: סך הכל, ולפי יום (לסרטון הסיכום השנתי)
    "game_playtime": "game_key TEXT PRIMARY KEY, total_seconds INTEGER NOT NULL DEFAULT 0, last_played_at TEXT",
    "game_playtime_daily": """game_key TEXT NOT NULL, day TEXT NOT NULL, seconds INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (game_key, day)""",
}
_upgrading = threading.Lock()   # הדף הראשון שולח כמה בקשות יחד, וכל אחת פותחת חיבור
Column = Tuple[int, str, str, int, Any, int]   # PRAGMA table_info: cid, name, type, notnull, default, pk


def _expected() -> Dict[str, List[Column]]:
    with closing(sqlite3.connect(":memory:")) as conn:
        for name, columns in TABLES.items():
            conn.execute(f"CREATE TABLE {name} ({columns})")
        return {name: conn.execute(f"PRAGMA table_info({name})").fetchall() for name in TABLES}


def _changes(found: Dict[str, List[Column]]) -> List[str]:
    """הפקודות שמביאות את הטבלאות הקיימות (שם -> עמודות) למבנה שכאן."""
    statements = [f"CREATE TABLE IF NOT EXISTS {name} ({columns})" for name, columns in TABLES.items() if not found.get(name)]
    for name, columns in _expected().items():
        existing = {column[1] for column in found.get(name) or []}
        for _cid, column, kind, notnull, default, pk in columns if existing else []:
            if column in existing or pk or (notnull and default is None):   # SQLite לא מאפשר להוסיף עמודה כזאת
                continue
            constant = default is not None and not str(default).upper().startswith("CURRENT_")
            statements.append(f"ALTER TABLE {name} ADD COLUMN {column} {kind}" + (" NOT NULL" if notnull else "")
                              + (f" DEFAULT {default}" if constant else ""))
    return statements


def _copy_before_upgrade(conn: sqlite3.Connection, old: int) -> None:
    path = next((row[2] for row in conn.execute("PRAGMA database_list") if row[1] == "main"), "")
    if not path or not conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' LIMIT 1").fetchone():
        return
    ours = os.path.normcase(os.path.realpath(path)) == os.path.normcase(os.path.realpath(data_paths.path(data_paths.BOT_DB)))
    folder = data_paths.path(data_paths.BACKUPS) if ours else os.path.join(os.path.dirname(path), data_paths.BACKUPS)
    target = os.path.join(folder, f"db_before_schema_{VERSION}_from_{old}.db")
    if os.path.exists(target):
        return
    tmp = f"{target}.{os.getpid()}.tmp"
    try:
        os.makedirs(folder, exist_ok=True)
        with closing(sqlite3.connect(tmp)) as copy:
            conn.backup(copy)
        os.rename(tmp, target)   # לא replace: העותק של מי שהגיע ראשון הוא מלפני השדרוג, ושלנו אולי כבר מאחריו
    except (OSError, sqlite3.Error) as e:
        if os.path.exists(target):   # תהליך אחר שעלה באותו רגע כבר שמר עותק
            return
        # השינויים כאן רק מוסיפים, אז עדיף להמשיך מאשר לחסום את האפליקציה כשאין מקום בדיסק
        print(f"[db] העותק לפני שדרוג מסד הנתונים נכשל: {e}")
    finally:
        try:
            os.remove(tmp)
        except OSError:   # כבר הועבר, או שאנטי-וירוס סורק אותו: קובץ זמני שנשאר לא מפיל את הבקשה
            pass


def ensure(conn: sqlite3.Connection) -> None:
    """כל הטבלאות קיימות ומעודכנות. קריאה אחת של מספר כשאין מה לעשות."""
    if conn.execute("PRAGMA user_version").fetchone()[0] >= VERSION:
        return
    with _upgrading:
        _upgrade(conn)


def _upgrade(conn: sqlite3.Connection) -> None:
    if conn.in_transaction:
        conn.commit()
    if conn.execute("PRAGMA user_version").fetchone()[0] >= VERSION:   # בקשה אחרת סיימה בזמן שחיכינו
        return
    _copy_before_upgrade(conn, conn.execute("PRAGMA user_version").fetchone()[0])
    conn.execute("BEGIN IMMEDIATE")   # תהליך אחר שמשדרג באותו רגע מסיים קודם, ואז כבר אין מה לשנות
    try:
        for statement in _changes({name: conn.execute(f"PRAGMA table_info({name})").fetchall() for name in TABLES}):
            conn.execute(statement)
        conn.execute(f"PRAGMA user_version = {max(VERSION, conn.execute('PRAGMA user_version').fetchone()[0])}")
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


async def ensure_async(conn: Any) -> None:
    """אותו דבר לחיבור של הבוט (aiosqlite). main.py קורא קודם ל-ensure(), שגם שומר עותק."""
    async def rows(sql: str) -> List[Any]:
        async with conn.execute(sql) as cursor:
            return list(await cursor.fetchall())

    if (await rows("PRAGMA user_version"))[0][0] >= VERSION:
        return
    for statement in _changes({name: await rows(f"PRAGMA table_info({name})") for name in TABLES}):
        await conn.execute(statement)
    await conn.execute(f"PRAGMA user_version = {VERSION}")
    await conn.commit()
