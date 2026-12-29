# utils/media/game_playtime.py
#
# שעות משחק מצטברות לכל משחק (מסך הסטטיסטיקות וסרטון ה-Wrapped), ב-DB המשותף (data_paths.BOT_DB). עד 2.5 האפליקציה השולחנית
# זיהתה משחק פעיל וספרה; היא הוסרה, וכאן נשארה הקריאה של מה שכבר נאסף.


from utils.shared import db, db_schema
from utils.shared import data_paths

# המפתחות ב-DB הם שמות ערכות הנושא של האפליקציה השולחנית, לא שמות המשחקים
GAME_DISPLAY_NAMES = {
    "Cyberpunk": "GTA5 / FiveM",
    "Green": "Minecraft",
    "Rocket League": "Rocket League",
}

DB_PATH = data_paths.path(data_paths.BOT_DB)


def _ensure_table():
    with db.connect(DB_PATH) as conn:
        db_schema.ensure(conn)


def get_playtime_summary():
    """[(display_name, total_seconds, last_played_at), ...] ממוין מהכי-הרבה
    שעות. display_name דרך GAME_DISPLAY_NAMES (נופל לשם ה-key הגולמי אם משחק
    כלשהו לא נמצא שם - לא אמור לקרות בפועל, אבל לא מונע הצגה אם קרה)."""
    _ensure_table()
    with db.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT game_key, total_seconds, last_played_at FROM game_playtime ORDER BY total_seconds DESC"
        ).fetchall()
    return [(GAME_DISPLAY_NAMES.get(key, key), total_seconds, last_played_at) for key, total_seconds, last_played_at in rows]


def get_playtime_summary_for_year(year):
    """כמו get_playtime_summary, אבל מסונן לשנה קלנדרית ספציפית בלבד (item:
    annual "Wrapped" video) - מבוסס על game_playtime_daily, לא על הסך-הכל
    המצטבר-לנצח. שנה בלי אף tick מוחזרת כרשימה ריקה, לא שגיאה."""
    _ensure_table()
    with db.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT game_key, SUM(seconds) FROM game_playtime_daily WHERE day LIKE ? GROUP BY game_key ORDER BY SUM(seconds) DESC",
            (f"{year}-%",),
        ).fetchall()
    return [(GAME_DISPLAY_NAMES.get(key, key), total_seconds) for key, total_seconds in rows]
