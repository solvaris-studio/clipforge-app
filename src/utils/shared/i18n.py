# utils/shared/i18n.py
#
# מנגנון תרגום פשוט: t(hebrew_text) מחזיר בעברית את הטקסט המקורי כמו שהוא, באנגלית את התרגום
# שכאן, ובכל שפה אחרת את התרגום של האנגלית מ-web/i18n/<code>.json (ui_catalog.py, 2.5) - ובלעדיו אנגלית. המפתח במילון התרגומים הוא תמיד
# הטקסט העברי המקורי (לא מזהה סמלי מופשט) - כך שאין צורך להמציא/לתחזק שמות
# מפתח נפרדים, וקל לראות בקוד בדיוק אילו טקסטים מתורגמים.
#
# עבור טקסט דינמי (עם ערכים משתנים כמו אחוזי CPU) - קוראים ל-t() עם התבנית
# בלבד (למשל "CPU: {pct}%") ומעצבים איתה אחרי, כדי שהתרגום יקרה על התבנית
# ולא על המחרוזת הסופית שכבר כוללת מספר ספציפי:
#     t("נמצאו {n} קבצים").format(n=total_files)
#
# מעבר שפה דורש הפעלה מחדש של האפליקציה - אותה מוסכמה בדיוק כמו מעבר Dark/Light
# ב-utils/shared/state.py (אין רענון חי של widgets קיימים בלי לבנות מחדש את כל העץ).

from contextlib import contextmanager
from contextvars import ContextVar

from utils.shared.state import state
from utils.shared.ui_catalog import from_english
from utils.shared.ui_language import LANGUAGES

_requested: ContextVar[str] = ContextVar("requested_language", default="")


def active_language():
    """השפה של הבקשה הנוכחית (request_language), ואחרת שפת ההתקנה."""
    return _requested.get() or state.language


@contextmanager
def request_language(code):
    """לשרת: בדף אפשר לבחור שפה אחרת משפת ההתקנה. קוד לא מוכר או ריק - שפת ההתקנה."""
    token = _requested.set(code if code in LANGUAGES else "")
    try:
        yield
    finally:
        _requested.reset(token)


# עברית -> אנגלית לטקסטים של השרת עצמו (utils/shared/diagnostics.py). שאר השפות: web/i18n/<קוד>.json, לפי האנגלית.
TRANSLATIONS = {
    "לא נמצא (חיפש: {exe})": "Not found (looked for: {exe})",
    "לא נמצא Python גלובלי - הרצת סקריפטים תיכשל (רלוונטי בעיקר לגרסה הארוזה/exe)": "No global Python found - running scripts will fail (mainly relevant to the packaged exe)",
    "פרשן Python להרצת סקריפטים": "Python interpreter for running scripts",
    "מסד נתונים (clipforge_data.db)": "Database (clipforge_data.db)",
    "{n} סקריפטים נבדקו": "{n} scripts checked",
    "תקינות תחבירית של my_scripts ({n} קבצים)": "my_scripts syntax check ({n} files)",
    "שטח פנוי בכונן הפרויקט": "Free space on the project drive",
    "{gb} GB פנויים": "{gb} GB free",
    "הבדיקה עצמה נכשלה: {error}": "The check itself failed: {error}",
    "תיקיית workspace/ (קליפים/תוצרים)": "workspace/ folder (clips/outputs)",
    "מנעול רינדור חוצה-תהליכים": "Cross-process render lock",
    "פנוי": "Available",
    "תקוע (PID {pid}) - ישוחרר אוטומטית בניסיון התפיסה הבא": "Stuck (PID {pid}) - will auto-release on the next acquire attempt",
    "תפוס כרגע (PID {pid}) - רינדור אחר פעיל": "Currently held (PID {pid}) - another render is active",
    "הערת המחשב למשימות מתוזמנות": "Waking the PC for scheduled tasks",
    "כבוי (מופעל במסך המשימות המתוזמנות)": "Off (turned on in the scheduler screen)",
    "מופעל, אבל 'Allow wake timers' כבוי בתוכנית החשמל של Windows - המחשב לא יתעורר": "On, but 'Allow wake timers' is off in the Windows power plan - the PC will not wake",
    "הרישום ב-Task Scheduler נכשל: {error}": "Registering with Task Scheduler failed: {error}",
    "מעיר ב-{time} ({task})": "Wakes at {time} ({task})",
    "מופעל - אין כרגע משימה קרובה": "On - no upcoming task right now",
    "תהליכי ffmpeg/ffprobe יתומים": "Orphaned ffmpeg/ffprobe processes",
    "Credentials מוגדרים (Gemini/Twitch/Discord)": "Credentials configured (Gemini/Twitch/Discord)",
    "מפתח Gemini API": "Gemini API key",
    "קובצי הנתונים ב-data/ (JSON)": "Data files in data/ (JSON)",
    "{n} תהליכים יתומים רצים (PIDs: {pids}) - כנראה תהליך הורה שנסגר/קרס בזמן שה-ffmpeg עדיין רץ": "{n} orphaned processes are running (PIDs: {pids}) - their parent process probably closed or crashed while ffmpeg was still running",
    "חסר - זיהוי AI של קליפים, כותרות ו-SEO יעבדו רק בתבנית/שיפוט מקומי. הגדר GEMINI_API_KEY ב-.env או ב-Credential Manager": "Missing - AI clip detection, titles and SEO will use only the template or the local model. Set GEMINI_API_KEY in .env or in Credential Manager",
    "{n} קבצים תקינים": "{n} valid files",
    "psutil לא מותקן - הבדיקה מדולגת": "psutil is not installed - the check is skipped",
    "אין תהליכי ffmpeg/ffprobe יתומים": "No orphaned ffmpeg/ffprobe processes",
    "מוגדר": "Configured",
    "תיקיית data/ עוד לא נוצרה - תיווצר בהרצה הראשונה": "The data/ folder does not exist yet - it is created on the first run",
    "קבצים פגומים (לא שונו): {files}": "Damaged files (not changed): {files}",
    "✅ בדיקת תקינות בהפעלה: ffmpeg, מפתח Gemini, שטח בדיסק וקובצי data/ תקינים": "✅ Startup check: ffmpeg, the Gemini key, disk space and the data/ files are fine",
    "בדיקת תקינות בהפעלה - נמצאו {n} בעיות:": "Startup check - {n} problems found:",
    "הבדיקה נכשלה: {error}": "The check failed: {error}",
    "מבנה לא צפוי": "Unexpected structure",
}


def _translate(text):
    english = TRANSLATIONS.get(text)
    return from_english(english, active_language()) if english else text


def t(text, /, **kwargs):
    # positional-only: placeholder בשם "text" (t("...{text}...", text=x)) לא מתנגש עם הפרמטר

    if active_language() != "he":
        text = _translate(text)

    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            pass

    return text
