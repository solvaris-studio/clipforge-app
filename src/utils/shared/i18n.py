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

import re
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache

from utils.shared.state import state
from utils.shared.ui_catalog import from_english
from utils.shared.ui_language import LANGUAGES, RTL_LANGUAGES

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

# כיוון הטקסט ב-Tk: אין לו כיוון פסקה, ולכן משפט מעורב ("פרסום Shorts עכשיו") או סימן פיסוק בסוף מצוירים משמאל לימין.
# סימן כיוון (RLE ... PDF) סביב הטקסט מסדר את זה, בתנאי שהגופן מכיל את האותיות: בגופן בלי עברית (Roboto, ברירת המחדל של
# customtkinter, ו-Consolas) Windows מצייר כל מילה בנפרד משמאל לימין. לכן כל האפליקציה ב-Segoe UI (ui/widgets.py).
# 2.5: קודם סדר המילים נהפך כאן בקוד. זה התאים ל-Roboto, והפך את כל הטקסטים שב-Segoe UI.
_RTL_LETTER = re.compile("[\u0590-\u06ff]")
_marks_on = False


def use_direction_marks(on=True):
    """רק האפליקציה השולחנית מדליקה: השרת והסקריפטים צריכים את הטקסט בלי תווים נוספים."""
    global _marks_on
    _marks_on = on


def mark_direction(text):
    if not _marks_on or not text or active_language() not in RTL_LANGUAGES or not _RTL_LETTER.search(text):
        return text
    return "\n".join(f"\u202b{line}\u202c" if line else line for line in text.split("\n"))


TRANSLATIONS = {
    # --- כללי / חלון ראשי ---
    "⚡ LAUNCHER - CONTROL CENTER PRO ⚡": "⚡ LAUNCHER - CONTROL CENTER PRO ⚡",
    "🚀 הסטודיו שלי": "🚀 My Studio",
    "🔍 חפש סקריפט...": "🔍 Search scripts...",
    "בחר סקריפט להפעלה": "Select a script to run",
    "⭐ מועדפים": "⭐ Favorites",
    "📋 הצג את כל הסקריפטים": "📋 Show all scripts",
    "📋 הצג פחות": "📋 Show less",
    "נא לבחור סקריפט מהרשימה": "Please select a script from the list",
    "סקריפט: {name} ({filename})": "Script: {name} ({filename})",
    "> נבחר להרצה: {name}.": "> Selected to run: {name}.",
    "מערכת בהמתנה": "System idle",
    "מוכן": "Ready",

    # --- קטגוריות סיידבר ---
    "🎬 פייפליין וידאו": "🎬 Video Pipeline",
    "📡 סטרימינג": "📡 Streaming",
    "🎮 Steam": "🎮 Steam",
    "🛠️ כלי עזר": "🛠️ Utilities",

    # --- HW monitor ---
    "CPU: {pct}%  [{spark}]": "CPU: {pct}%  [{spark}]",
    "RAM: {pct}%  [{spark}]": "RAM: {pct}%  [{spark}]",
    "GPU: {pct}%": "GPU: {pct}%",
    "GPU: -": "GPU: -",
    "GPU: לא זמין (אין NVIDIA)": "GPU: unavailable (no NVIDIA)",
    "VRAM: -": "VRAM: -",
    "VRAM: {pct}%": "VRAM: {pct}%",

    # --- Command Palette ---
    "🔍 חיפוש פקודות וסקריפטים": "🔍 Search Commands & Scripts",
    "חפש סקריפט... (Ctrl+K)": "Search scripts... (Ctrl+K)",

    # --- טאבים ---
    "🎮 לוח בקרה": "🎮 Dashboard",
    "🤖 ניהול דיסקורד": "🤖 Discord Management",
    "🎨 עיצוב וממשק": "🎨 Design & Interface",
    "⚙️ הגדרות": "⚙️ Settings",
    "🔊 סאונדבורד": "🔊 Soundboard",
    "🌐 הגדרות גלובליות": "🌐 Global Settings",
    "📊 סטטיסטיקות": "📊 Statistics",
    "שחזר חלון": "Restore Window",
    "סגור לגמרי": "Close Completely",

    # --- Dashboard ---
    "> מערכת מודולרית מוכנה לפעולה. בחר סקריפט.": "> Modular system ready. Select a script.",
    "▶ הרץ סקריפט": "▶ Run Script",
    "▶ מריץ את {name}...": "▶ Running {name}...",
    "🛑 עצור": "🛑 Stop",
    "ממתין בתור": "Queued",
    "ריצה פעילה ברקע": "Running in background",
    "⚠️ גיבוי אוטומטי נכשל: {error}": "⚠️ Automatic backup failed: {error}",
    "💾 גיבוי אוטומטי הושלם - {n} קבצים הועתקו ל-{path}": "💾 Automatic backup complete - {n} files copied to {path}",
    "{sec} שניות": "{sec}s",
    "{minutes} דקות": "{minutes}m",
    "הסתיים בהצלחה": "completed successfully",
    "נכשל": "failed",
    "💤 מצב לילה - כיבוי אוטומטי": "💤 Night Mode - Automatic Shutdown",
    "🛑 בטל כיבוי": "🛑 Cancel Shutdown",
    "הריצה הסתיימה בהצלחה.\nהמחשב יכבה בעוד {sec} שניות.": "The run completed successfully.\nThe computer will shut down in {sec} seconds.",
    "🗂️ {n} משימות ממתינות בתור": "🗂️ {n} tasks queued",
    "🗂️ {n} בתור ({light} קל, {heavy} כבד)": "🗂️ {n} queued ({light} light, {heavy} heavy)",
    "⚠️ מנעול רינדור תקוע (PID {pid}, {age})": "⚠️ Render lock stuck (PID {pid}, {age})",
    "🔒 רינדור אחר תפוס (PID {pid}, {age})": "🔒 Another render in progress (PID {pid}, {age})",
    "{icon} **{name}** {status} (משך ריצה: {duration})": "{icon} **{name}** {status} (run time: {duration})",
    "{status} - משך ריצה: {duration}": "{status} - run time: {duration}",

    # --- Settings tab ---
    "⚙️ הגדרות עבור הסקריפט הנבחר": "⚙️ Settings for the selected script",
    "⚙️ הגדרות עבור {name} ({filename})": "⚙️ Settings for {name} ({filename})",
    "אין תיאור זמין לסקריפט זה.": "No description available for this script.",
    "📂 בחר תיקיית סרטוני גיימפליי": "📂 Choose gameplay footage folder",
    "לא נבחרה תיקיית מקור": "No source folder selected",
    "לא נבחרה תיקייה": "No folder selected",

    # --- Rocket Settings panel ---
    "🎬 הגדרות נתיבים, מונה ופרופילים עבור Rocket Shorts": "🎬 Paths, counter, and quality profiles for Rocket Shorts",
    "תיקיית קליפים (Import):": "Clips folder (Import):",
    "תיקיית ייצוא (Export):": "Export folder:",
    "תמונת Overlay:": "Overlay image:",
    "עיון...": "Browse...",
    "גרור לכאן תיקייה...": "Drag a folder here...",
    "מספר מונה קליפ נוכחי (#):": "Current clip counter (#):",
    "פרופיל איכות ואיכות וידאו:": "Quality profile:",
    "ריקאפ שבועי אוטומטי (דרך הבוט):": "Automatic weekly recap (via bot):",
    "הפעל": "Enable",
    "💾 שמור הגדרות Rocket": "💾 Save Rocket Settings",
    "🌊 תצוגת גל קול": "🌊 Waveform Preview",
    "🚀 Max Quality (HEVC NVENC, P7)": "🚀 Max Quality (HEVC NVENC, P7)",
    "📱 Balanced (HEVC NVENC, P5)": "📱 Balanced (HEVC NVENC, P5)",
    "⚡ Fast Render (HEVC NVENC, P1)": "⚡ Fast Render (HEVC NVENC, P1)",
    "🧪 AV1 Next-Gen (NVENC, P5)": "🧪 AV1 Next-Gen (NVENC, P5)",
    "💻 CPU Fallback (H.264, Medium)": "💻 CPU Fallback (H.264, Medium)",
    "ערוץ קול לזיהוי חברים (ריק=כבוי):": "Voice channel for friend detection (empty=off):",
    "מזהה ערוץ קול": "Voice channel ID",
    "שני": "Mon", "שלישי": "Tue", "רביעי": "Wed", "חמישי": "Thu", "שישי": "Fri", "שבת": "Sat", "ראשון": "Sun",

    # --- Global settings ---
    "🎨 שליטה ברכיבי עיצוב, אפקטים וממשק": "🎨 Design, effects, and interface controls",
    "💽 כונן עבודה מקור:": "💽 Source working drive:",
    "סורק...": "Scanning...",
    "כונן חיצוני / NAS": "External drive / NAS",
    "🔥 מצב טורבו (סגירת תוכנות רקע במשחק)": "🔥 Turbo Mode (close background apps during games)",
    "📂 בחר תיקיית גיבוי": "📂 Choose backup folder",
    "גיבוי תוצרים אוטומטי לתיקייה שנבחרה בסיום ריצה": "Automatically back up output to the selected folder when a run finishes",
    "💤 מצב לילה (כיבוי אוטומטי בסיום)": "💤 Night Mode (auto shutdown when done)",
    "💾 שמור הגדרות גלובליות": "💾 Save Global Settings",
    "{gb} GB פנוי": "{gb} GB free",
    "🌗 מצב עיצוב (נדרשת הפעלה מחדש)": "🌗 Design Mode (restart required)",
    "מצב בהיר (Light Mode)": "Light Mode",
    "🌐 שפה (נדרשת הפעלה מחדש) / Language (restart required)": "🌐 Language (restart required)",
    "טבעות ניצולת מעגליות (CPU/RAM)": "Circular usage rings (CPU/RAM)",
    "מגירת התראות נשלפת (🔔)": "Pull-out notification drawer (🔔)",
    "חלון פקודות מהיר (Ctrl+K)": "Quick command palette (Ctrl+K)",
    "אפקט שקיפות חלון (Alpha Glass)": "Window transparency effect (Alpha Glass)",
    "אפקטים קוליים לממשק (UI Sound FX)": "UI sound effects",
    "צביעה אוטומטית של מילות מפתח בלוגים": "Automatic keyword highlighting in logs",
    "באנר אזהרת עומס מערכת (CPU High Alert)": "System overload warning banner (CPU High Alert)",
    "סרגל קיצורי מקלדת בתחתית הלוג": "Keyboard shortcut bar at the bottom of the log",

    # --- Bot tab ---
    "בקרה ולוגים": "Control & Logs",
    "RSS & AI": "RSS & AI",
    "הפעל בוט 🚀": "Start Bot 🚀",
    "כבה בוט 🛑": "Stop Bot 🛑",
    "סטטוס בוט: כבוי 🔴": "Bot status: Off 🔴",
    "סטטוס בוט: מחובר ורץ 🟢": "Bot status: Connected & Running 🟢",
    "ערוץ דיסקורד ID": "Discord Channel ID",
    "כתובת RSS": "RSS URL",
    "שם המקור": "Source name",
    "הוסף מקור": "Add source",
    "מחיקה": "Delete",
    "App ID": "App ID",
    "שם משחק": "Game name",
    "עקוב": "Track",
    "📰 {name} | ערוץ: {channel_id}": "📰 {name} | Channel: {channel_id}",
    "🎮 {name} ({app_id}) | ערוץ: {channel_id}": "🎮 {name} ({app_id}) | Channel: {channel_id}",
    "\n--- הבוט כובה על ידי המשתמש ---": "\n--- Bot stopped by user ---",
    "\n[שגיאה בהרצה]: {error}": "\n[Run error]: {error}",

    # --- Stats tab ---
    "🎬 גלריית קליפים מסווגים": "🎬 Classified Clips Gallery",
    "🔍 חפש לפי שם קליפ...": "🔍 Search by clip name...",
    "🏷️ כל התגיות": "🏷️ All tags",
    "בחר סרטון מהגלריה ליצוא": "Select a video from the gallery to export",
    "🎮 שעות משחק": "🎮 Hours Played",
    "עוד לא נרשם זמן משחק.": "No playtime recorded yet.",
    "{name}: {hours:.1f} שעות": "{name}: {hours:.1f} hours",
    "📅 קליפים שנלכדו ({days} ימים אחרונים)": "📅 Clips Captured (last {days} days)",
    "🎵 TikTok Export Pro": "🎵 TikTok Export Pro",
    "📺 YouTube Export Pro": "📺 YouTube Export Pro",
    "🔗 העלאה אוטומטית פעילה": "🔗 Automatic upload active",
    "🔗 פותח דפדפן (הגדר client_secret.json להעלאה אוטומטית)": "🔗 Opens browser (set up client_secret.json for automatic upload)",
    "📜 היסטוריית ריצות אחרונות": "📜 Recent Run History",
    "עוד לא בוצעו ריצות.": "No runs yet.",
    "נבחר: {name}": "Selected: {name}",
    "⏳ מעלה... {pct}%": "⏳ Uploading... {pct}%",
    "✅ הועלה ל-YouTube! ID: {id}": "✅ Uploaded to YouTube! ID: {id}",
    "❌ העלאה נכשלה: {error}": "❌ Upload failed: {error}",
    "📈 אנליטיקס YouTube": "📈 YouTube Analytics",
    'עוד לא הועלו סרטונים דרך "📺 YouTube Export Pro".': 'No videos uploaded via "📺 YouTube Export Pro" yet.',
    "עוד לא רוענן": "Not refreshed yet",
    "מאז ההחלפה": "since switching",
    "🖼️ תמונות ממוזערות": "🖼️ Thumbnails",
    "🖼️ תמונות ממוזערות מועמדות": "🖼️ Candidate Thumbnails",
    "אין תמונות מועמדות לסרטון הזה.": "No candidate thumbnails for this video.",
    "✅ הגדר": "✅ Set",

    # --- Soundboard ---
    "🔊 פאנל אפקטים קוליים לסטרימינג": "🔊 Streaming Sound Effects Panel",

    # --- Approvals tab (item: mobile-friendly clip-approval view) ---
    "✅ אישור קליפים": "✅ Clip Approvals",
    "אין קליפים שממתינים לאישור כרגע.": "No clips waiting for approval right now.",
    "🎮 {game} · {created_at}": "🎮 {game} · {created_at}",
    "✅ אשר לרינדור": "✅ Approve for render",
    "❌ דחה": "❌ Reject",

    # --- gui_manager.pyw: header/notifications/log ---
    "🔔 מרכז התראות": "🔔 Notification Center",
    "⚠️ אזהרה: ניצולת מעבד/זיכרון גבוהה במיוחד!": "⚠️ Warning: unusually high CPU/RAM usage!",
    "📐 מצב מרוכז": "📐 Compact Mode",
    "📖 מורחב": "📖 Expanded",
    "📐 מרוכז": "📐 Compact",
    "📝 מרכז לוגים מאוחד (זמן אמת)": "📝 Unified Log Center (real-time)",
    "⌨️ קיצורים: Ctrl+K (חיפוש) | Ctrl+L (ניקוי לוג)": "⌨️ Shortcuts: Ctrl+K (search) | Ctrl+L (clear log)",
    "↕️ גודל לוג": "↕️ Log Size",
    "🧹 ניקוי (Ctrl+L)": "🧹 Clear (Ctrl+L)",
    "📂 פתח תיקיית תוצרים": "📂 Open Output Folder",
    "🛑 עצור רינדור": "🛑 Stop Render",
    "🔍 חיפוש": "🔍 Search",
    "🔌 ניהול שירותי רשת": "🔌 Network Services Management",
    "שרת Docker": "Docker Server",
    "סטטוס ClipForge": "ClipForge Status",
    "פעיל": "Active",
    "לא פעיל": "Inactive",

    # --- gui_manager.pyw: Rocket Settings panel (file dialogs etc.) ---
    "בחר תיקייה לחיפוש סרטונים לעריכה (Import)": "Choose a folder to find videos to edit (Import)",
    "בחר תיקייה לשמירת התוצרים המרונדרים (Export)": "Choose a folder to save rendered output (Export)",
    "בחר קובץ תמונת Overlay / לוגו": "Choose an overlay image / logo file",
    "בחר סרטון להצגת גל קול": "Choose a video to display its waveform",
    "טוען נתוני שמע...": "Loading audio data...",
    "שגיאה בטעינת השמע: {error}": "Error loading audio: {error}",

    # --- gui_manager.pyw: log messages ---
    "מבצע בדיקת תקינות רכיבי מערכת...": "Running system health check...",
    "FFmpeg זוהה בהצלחה (מצורף לפרויקט או במערכת).": "FFmpeg detected successfully (bundled or system-installed).",
    "FFmpeg לא נמצא (לא ב-ffmpeg/bin/ ולא ב-PATH)! חלק מאפשרויות הרינדור לא יעבדו.": "FFmpeg not found (not in ffmpeg/bin/ or PATH)! Some rendering features won't work.",
    "מאיץ חומרה Nvidia (NVENC) זמין ופעיל.": "NVIDIA hardware accelerator (NVENC) available and active.",
    "מאיץ Nvidia לא זוהה - הרינדור יפעל במצב תוכנתי/CPU.": "NVIDIA accelerator not detected - rendering will run in software/CPU mode.",
    "מערכת השליטה מוכנה!": "Control system ready!",
    "המונה עודכן ידנית ל: #{val}": "Counter manually updated to: #{val}",
    "פרופיל איכות הוחל: {name}": "Quality profile applied: {name}",
    "שגיאה בהחלת פרופיל: {error}": "Error applying profile: {error}",
    "תיקיית קליפים עודכנה מגרירה: {dir}": "Clips folder updated via drag-drop: {dir}",
    "הגדרות נשמרו! Import: {input} | Export: {output}": "Settings saved! Import: {input} | Export: {output}",
    "שגיאה בשמירת הגדרות Rocket: {error}": "Error saving Rocket settings: {error}",
    "תיקיית התוצרים נפתחה: {path}": "Output folder opened: {path}",
    "תיקיית התוצרים אינה קיימת עדיין.": "Output folder doesn't exist yet.",
    "התקבלה הוראת ביטול: כל תהליכי הרינדור הופסקו בהצלחה!": "Cancel command received: all render processes stopped successfully!",
    "שגיאה בביטול התהליך: {error}": "Error cancelling the process: {error}",
    "האפליקציה מוזערה למגש המערכת. לחץ על האייקון כדי לשחזר.": "The app was minimized to the system tray. Click the icon to restore.",
    "קיצור מקלדת גלובלי פעיל: Ctrl+Alt+R מריץ את הסקריפט האחרון.": "Global hotkey active: Ctrl+Alt+R runs the last script.",
    "לא ניתן היה לרשום קיצור מקלדת גלובלי (ייתכן שנדרשות הרשאות מנהל): {error}": "Could not register global hotkey (admin permissions may be required): {error}",
    "מצב העיצוב נשמר - סגור ופתח מחדש את האפליקציה כדי שהשינוי ייכנס לתוקף.": "Design mode saved - close and reopen the app for the change to take effect.",
    "השפה נשמרה - סגור ופתח מחדש את האפליקציה כדי שהשינוי ייכנס לתוקף. / Language saved - restart the app to apply.": "Language saved - close and reopen the app for the change to take effect.",
    "הגדרת עיצוב [{key}] שונתה ל: {state}": "Design setting [{key}] changed to: {state}",
    "מצב חלון תמיד עליון: {state}": "Always-on-top window mode: {state}",
    "מתבצע ניסיון אימות מול קונטיינרים של Docker ברשת...": "Attempting to verify Docker containers on the network...",
    "שרת Docker הופעל בהצלחה!": "Docker server started successfully!",
    "שגיאה בהפעלת Docker: {error}": "Error starting Docker: {error}",
    "התקבלה הוראת ניתוק משירותי Docker.": "Disconnect command received from Docker services.",
    "סטטוס הבוט שונה מהתפריט המהיר ל: {state}.": "Bot status changed from the quick menu to: {state}.",
    "נבחר סקריפט חדש בממשק: {name}": "New script selected in the interface: {name}",
    "סטטוס מערכת עודכן: {text}": "System status updated: {text}",
    "צבעי הממשק עודכנו אוטומטית לפי פרופיל: {name}": "Interface colors automatically updated for profile: {name}",
    "מופעל": "On",
    "כבוי": "Off",
    "❌ שגיאה בהפעלת הסקריפט: {error}\n": "❌ Error launching script: {error}\n",
    "🩺 אבחון מערכת": "🩺 System Diagnostics",
    "בודק...": "Checking...",
    "הבדיקה הושלמה.": "Check complete.",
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
    "מופעל, אבל 'Allow wake timers' כבוי בתוכנית החשמל של Windows - המחשב לא יתעורר":
        "On, but 'Allow wake timers' is off in the Windows power plan - the PC will not wake",
    "הרישום ב-Task Scheduler נכשל: {error}": "Registering with Task Scheduler failed: {error}",
    "מעיר ב-{time} ({task})": "Wakes at {time} ({task})",
    "מופעל - אין כרגע משימה קרובה": "On - no upcoming task right now",
    "🔄 איפוס הגדרות לברירת מחדל": "🔄 Reset Settings to Default",
    "🔄 איפוס הגדרות": "🔄 Reset Settings",
    "לאפס את כל ההגדרות לברירת מחדל? הגדרות נוכחיות יגובו ל-config.json.bak.\nיידרש הפעלה מחדש של התוכנה.": "Reset all settings to default? Current settings will be backed up to config.json.bak.\nThe app will need to be restarted.",
    "שגיאה": "Error",
    "הגיבוי נכשל, האיפוס בוטל: {error}": "Backup failed, reset cancelled: {error}",
    "ההגדרות אופסו. הפעל מחדש את התוכנה כדי שהשינוי ייכנס לתוקף.": "Settings have been reset. Restart the app for the change to take effect.",
    "🎨 ערכת נושא": "🎨 Theme",
    "🎨 מותאם אישית...": "🎨 Custom...",
    "בחר צבע accent מותאם אישית": "Choose a custom accent color",
    "👋 ברוך הבא ל-Launcher": "👋 Welcome to Launcher",
    "👋 ברוך הבא!": "👋 Welcome!",
    "1️⃣ בטאב 'הגדרות' - בחר תיקיית גיימפליי (רק לסקריפטים שצריכים תיקיית עבודה).": "1️⃣ In the 'Settings' tab - pick a gameplay folder (only needed for scripts that require a working folder).",
    "2️⃣ לחץ על 🩺 בפינה העליונה כדי לוודא שהמערכת מוכנה (ffmpeg, Python, מסד נתונים).": "2️⃣ Click 🩺 in the top corner to make sure the system is ready (ffmpeg, Python, database).",
    "3️⃣ בחר סקריפט מהסיידבר ולחץ 'הרץ סקריפט' בלשונית 'לוח בקרה'.": "3️⃣ Pick a script from the sidebar and click 'Run Script' in the 'Dashboard' tab.",
    "💡 ⚡ ליד סקריפט = רץ מיד, לא מחכה בתור. ⚠️ = מזיז/משנה קבצים קיימים.": "💡 ⚡ next to a script = runs immediately, no queue wait. ⚠️ = moves/changes existing files.",
    "✅ הבנתי, אל תראה שוב": "✅ Got it, don't show again",
    "יומי": "Daily",
    "שבועי": "Weekly",
    "כל X שעות": "Every X hours",
    "⏰ הוסף משימה מתוזמנת חדשה": "⏰ Add a New Scheduled Task",
    "אין סקריפטים זמינים": "No scripts available",
    "סקריפט:": "Script:",
    "תדירות:": "Frequency:",
    "שעה (HH:MM):": "Time (HH:MM):",
    "יום (לשבועי):": "Day (for weekly):",
    "מספר שעות (ל'כל X שעות'):": "Number of hours (for 'every X hours'):",
    "➕ הוסף משימה מתוזמנת": "➕ Add Scheduled Task",
    "📋 משימות מתוזמנות": "📋 Scheduled Tasks",
    "כל יום ב-{time}": "Every day at {time}",
    "כל {weekday} ב-{time}": "Every {weekday} at {time}",
    "כל {hours} שעות": "Every {hours} hours",
    "אין משימות מתוזמנות עדיין.": "No scheduled tasks yet.",
    "🗑️ מחק": "🗑️ Delete",
    "⏰ תזמון": "⏰ Scheduler",
    "⏰ הרצה מתוזמנת התחילה: {name}": "⏰ Scheduled run started: {name}",
    "שגיאה בבדיקת משימות מתוזמנות: {error}": "Error checking scheduled tasks: {error}",

    # --- my_scripts/video/dataviz_maker.py (סרטוני נתונים) ---
    "[ERROR] לא נמצא אף פרק (תיקייה עם config.yaml) ב-{folder}.": "[ERROR] No episode (a folder with config.yaml) found in {folder}.",
    "[INFO] נמצאו {n} פרקים: {names}": "[INFO] Found {n} episodes: {names}",
    "[ERROR] הגדרות לא תקינות בפרק {name}:": "[ERROR] Invalid settings in episode {name}:",
    "[ERROR] קריאת הנתונים של {name} נכשלה: {error}": "[ERROR] Reading the data of {name} failed: {error}",
    "[INFO] {name}: {frames} פריימים, {seconds} שניות ({chart}, מצב {mode})": "[INFO] {name}: {frames} frames, {seconds} seconds ({chart}, {mode} mode)",
    "[APPROVED] {n} סטילס נשמרו ב-{folder}": "[APPROVED] {n} stills saved in {folder}",
    "[ERROR] שטח פנוי לא מספיק ב-{folder} - מדלג על {name}.": "[ERROR] Not enough free space in {folder} - skipping {name}.",
    "⏳ ממתין לסיום רינדור אחר שרץ כרגע (GUI/דפדפן/בוט)...": "⏳ Waiting for another render that is running now (GUI/browser/bot)...",
    "[ERROR] הרינדור של {name} נכשל: {error}": "[ERROR] Rendering {name} failed: {error}",
    "[APPROVED] נוצר: {path}": "[APPROVED] Created: {path}",
    "[SUCCESS] העיבוד הסתיים.": "[SUCCESS] Processing finished.",

    # --- 2.5: טקסטים שהוצגו בעברית גם באנגלית (tests/gui/test_desktop_languages.py מוודא שלא חסר אף אחד) ---
    "\n[קריסה] הבוט נסגר בלי שביקשת - מפעיל מחדש אוטומטית ({n}/{max})...":
        "\n[Crash] The bot closed without being asked to - restarting it automatically ({n}/{max})...",
    "סטטוס בוט: קרס - נדרשת הפעלה ידנית 🔴": "Bot status: Crashed - start it manually 🔴",
    "סטטוס בוט: שגיאת הגדרה - ראו את הלוג 🔴": "Bot status: Configuration error - see the log 🔴",
    "\n[שגיאת הגדרה] הבוט לא הופעל מחדש - תקן את ההגדרה שמופיעה למעלה ולחץ שוב על 'הפעל בוט'.":
        "\n[Configuration error] The bot was not restarted - fix the setting shown above and click 'Start Bot' again.",
    "\n[קריסה חוזרת] הבוט קרס {n} פעמים ב-5 הדקות האחרונות - עצירת ניסיונות הפעלה מחדש אוטומטיים. תקן את הבעיה ולחץ שוב על 'הפעל בוט' ידנית.":
        "\n[Repeated crash] The bot crashed {n} times in the last 5 minutes - no more automatic restarts. Fix the problem and click 'Start Bot' again.",
    "🔗 פייפליין - הרצת כמה סקריפטים ברצף": "🔗 Pipeline - Run several scripts in a row",
    "⏸️ השהה": "⏸️ Pause",
    "🔗 פייפליין": "🔗 Pipeline",
    "🔍 חפש בקונסולה...": "🔍 Search the console...",
    "מושהה": "Paused",
    "סקריפטים זמינים": "Available scripts",
    "סדר הפייפליין": "Pipeline order",
    "📜 עוד לא בוצעו ריצות.": "📜 No runs yet.",
    "📜 ריצות אחרונות: ": "📜 Recent runs: ",
    "הריצה התחילה...": "The run has started...",
    "▶️ המשך": "▶️ Resume",
    "הגיע ל-50% מהריצה...": "The run has reached 50%...",
    "בחר סקריפטים לפי הסדר הרצוי. כל שלב מתחיל רק אחרי שהקודם הצליח, על אותה תיקיית עבודה שנבחרה למעלה.":
        "Choose scripts in the order you want. Each step starts only after the previous one succeeded, on the working folder selected above.",
    "🗑️ נקה הכל": "🗑️ Clear All",
    "▶ הרץ פייפליין": "▶ Run Pipeline",
    " · עוד {n} בתור": " · {n} more queued",
    "✅ הפייפליין הושלם בהצלחה ({n} שלבים).\n": "✅ The pipeline completed successfully ({n} steps).\n",
    "❌ הפייפליין נעצר - שלב {step} נכשל.\n": "❌ The pipeline stopped - step {step} failed.\n",
    "הפייפליין ריק - הוסף סקריפטים מלמעלה.": "The pipeline is empty - add scripts from the list above.",
    "🔐 גיבוי מוצפן": "🔐 Encrypted Backup",
    "הזן סיסמה לגיבוי (תידרש שוב בשחזור):": "Enter a password for the backup (you will need it to restore):",
    "הגיבוי נוצר בהצלחה ({count} קבצים):\n{path}": "The backup was created ({count} files):\n{path}",
    "♻️ שחזור מגיבוי מוצפן": "♻️ Restore from Encrypted Backup",
    "הזן את הסיסמה של הגיבוי הזה:": "Enter this backup's password:",
    "שוחזרו {count} קבצים. הפעל מחדש את התוכנה כדי שהשינוי ייכנס לתוקף.": "{count} files restored. Restart the app for the change to take effect.",
    "שמור גיבוי מוצפן בשם": "Save encrypted backup as",
    "בחר קובץ גיבוי מוצפן": "Choose an encrypted backup file",
    "לשחזר מהגיבוי הזה? כל קובץ קיים שיידרס יגובה קודם ל-.bak, אבל מומלץ לוודא שהבוט אינו פעיל.\nיידרש הפעלה מחדש של התוכנה.":
        "Restore from this backup? Every existing file that is overwritten is first saved as .bak, but make sure the bot is not running.\nThe app will need to be restarted.",
    "🔐 צור גיבוי מוצפן": "🔐 Create an encrypted backup",
    "♻️ שחזר מגיבוי מוצפן": "♻️ Restore from an encrypted backup",
    "חודשי": "Monthly",
    "שנתי": "Yearly",
    "רינדורים מקבילים (NVENC):": "Parallel renders (NVENC):",
    "🎮 גלה מגבלה בפועל": "🎮 Detect the actual limit",
    "ריקאפ אוטומטי (דרך הבוט):": "Automatic recap (via the bot):",
    "כתוביות אוטומטיות (תמלול Whisper):": "Automatic captions (Whisper transcription):",
    "תרגם לאנגלית": "Translate to English",
    "קיצור מקלדת ל-Clip That! (OBS, ריק=כבוי):": "Clip That! hotkey (OBS, empty = off):",
    "תיקיית מעקב (Streamlabs/ShadowPlay, ריק=כבוי):": "Watch folder (Streamlabs/ShadowPlay, empty = off):",
    "תיקיית הפלט של תוכנת הלכידה": "The capture program's output folder",
    "בודק... (מריץ כמה קידודי NVENC זעירים בו-זמנית, עד כמה שניות)": "Checking... (running a few tiny NVENC encodes at once, up to a few seconds)",
    "בחר את תיקיית הפלט של תוכנת הלכידה": "Choose the capture program's output folder",
    "✅ הכרטיס תומך ב-{n} רינדורים מקבילים בפועל - הוחל אוטומטית (זכור/י ללחוץ 'שמור הגדרות').":
        "✅ The card supports {n} parallel renders - applied automatically (remember to click 'Save Settings').",
    "לא זוהה NVENC פעיל (אין GPU של NVIDIA, או שהוא לא נתמך) - ההגדרה הידנית נשארת ללא שינוי.":
        "No active NVENC detected (no NVIDIA GPU, or it isn't supported) - the manual setting is unchanged.",
    "ללא מחיקה": "Keep forever",
    "בחר פרופיל...": "Choose a profile...",
    "☁️ Gemini (מדויק יותר, בתשלום/מכסה)": "☁️ Gemini (more accurate, paid/quota)",
    "💻 מקומי - Ollama (חינמי, פחות מדויק)": "💻 Local - Ollama (free, less accurate)",
    "⬆️⬅️ שמאל-עליון": "⬆️⬅️ Top left",
    "⬆️ מרכז-עליון": "⬆️ Top center",
    "⬆️➡️ ימין-עליון": "⬆️➡️ Top right",
    "⬇️⬅️ שמאל-תחתון": "⬇️⬅️ Bottom left",
    "⬇️ מרכז-תחתון": "⬇️ Bottom center",
    "⬇️➡️ ימין-תחתון": "⬇️➡️ Bottom right",
    "⏺️ מרכז": "⏺️ Center",
    "H.264 (CPU, תאימות מקסימלית)": "H.264 (CPU, most compatible)",
    "AV1 (GPU NVENC, הדור הבא)": "AV1 (GPU NVENC, next generation)",
    "👤 פרופילים": "👤 Profiles",
    "📐 פורמט וקרופ": "📐 Format and crop",
    "✂️ חיתוך וזמנים": "✂️ Trimming and timing",
    "🔊 אודיו": "🔊 Audio",
    "🎨 צבע ופילטרים ויזואליים": "🎨 Color and visual filters",
    "🎞️ תנועה ו-FPS": "🎞️ Motion and FPS",
    "💬 כתוביות": "💬 Captions",
    "📦 קידוד ויצוא": "📦 Encoding and export",
    "⚙️ משאבי-מחשב ותשתית": "⚙️ Computer resources",
    "תחתון": "Bottom",
    "עליון": "Top",
    "מרכז": "Center",
    "גבוה (ברירת מחדל)": "High (default)",
    "בינוני": "Medium",
    "נמוך": "Low",
    "אוטומטי (לפי עומס)": "Auto (by load)",
    "כבוי (ברירת מחדל)": "Off (default)",
    "שניהם": "Both",
    "📖 מקראה - כל ההגדרות בעורך-העל": "📖 Glossary - every setting in the super-editor",
    "שינויים לא-שמורים": "Unsaved changes",
    "יש שינויים לא-שמורים בפרופיל הנוכחי. לעבור בכל זאת ולוותר עליהם?": "The current profile has unsaved changes. Switch anyway and discard them?",
    "⭐ הגדר מועדפים": "⭐ Choose Favorites",
    "פרופיל נשמר": "Profile saved",
    "פרופיל עודכן": "Profile updated",
    "📂 עיון...": "📂 Browse...",
    "שיפוט קליפים באמצעות:": "Judge clips using:",
    "🔄 עדכן": "🔄 Update",
    "✏️ שנה שם": "✏️ Rename",
    "למשל: קליפים של משחקים": "For example: gameplay clips",
    "🖼️ עיון...": "🖼️ Browse...",
    "💡 אפשר לגרור את ה-watermark למעלה למיקום מדויק": "💡 You can drag the watermark above to an exact position",
    "↩️ בטל מיקום מותאם (חזרה לרשימה)": "↩️ Cancel the custom position (back to the list)",
    "עד הסוף": "To the end",
    "למשל 30 או 30000/1001": "For example 30 or 30000/1001",
    "שמור אודיו": "Keep audio",
    "חפש מונח...": "Search a term...",
    "● שינויים לא-שמורים": "● Unsaved changes",
    "איפוס לברירת מחדל": "Reset to default",
    "לאפס את כל הגדרות עורך-העל לברירת המחדל? פרופילים שמורים לא יימחקו.":
        "Reset all super-editor settings to default? Saved profiles are not deleted.",
    "שינוי שם פרופיל": "Rename Profile",
    "גרור תיקייה/קובץ וידאו לכאן, או הקלד נתיב...": "Drag a folder or video file here, or type a path...",
    "הקלד נתיב תיקייה...": "Type a folder path...",
    "גרור תמונת watermark לכאן, או הקלד נתיב...": "Drag a watermark image here, or type a path...",
    "הקלד נתיב לתמונת watermark...": "Type the path of a watermark image...",
    "{n} מתגים פעילים": "{n} switches on",
    "{n} שדות מלאים": "{n} fields filled in",
    "ללא הגדרות מיוחדות": "No special settings",
    "💾 שמור פרופיל": "💾 Save Profile",
    '👋 טיפ: אפשר לסמן הגדרות כ⭐מועדפות (בקטגוריית "פרופילים"), לגרור watermark ישירות על התצוגה המקדימה, וללחוץ "📖 מקראה" לכל ההסברים במקום אחד.':
        '👋 Tip: you can mark settings as ⭐favorites (in the "Profiles" category), drag the watermark right on the preview, and click "📖 Glossary" for all the explanations in one place.',
    "הבנתי": "Got it",
    "פרופיל מוכן:": "Ready-made profile:",
    "📖 מקראה": "📖 Glossary",
    "↺ אפס לברירת מחדל": "↺ Reset to default",
    "שמור את ההגדרות הנוכחיות כפרופיל שלי:": "Save the current settings as my profile:",
    "⭐ הגדר מועדפים...": "⭐ Choose favorites...",
    "אורך יעד לטיימלאפס (שניות):": "Timelapse target length (seconds):",
    "סגור": "Close",
    "✅ סגור ושמור": "✅ Close and Save",
    'אין מועדפים עדיין - לחץ "⭐ הגדר מועדפים..." בקטגוריית "פרופילים" כדי לבחור.':
        'No favorites yet - click "⭐ Choose favorites..." in the "Profiles" category to pick some.',
    "🕐 הורצו לאחרונה": "🕐 Recently run",
    "📈 ניצולת לאורך זמן": "📈 Usage over time",
    "מהיר יותר": "faster",
    "איטי יותר": "slower",
    "↩️ בטל פעולה אחרונה": "↩️ Undo the last action",
    "⚡ --hwaccel ב-video_editor.py: {pct}% {direction} בממוצע ({n1} ריצות לעומת {n2})":
        "⚡ --hwaccel in video_editor.py: {pct}% {direction} on average ({n1} runs compared with {n2})",
    "לא נמצאו ריצות תואמות.": "No matching runs found.",
    "↩️ הוחזרו {restored} קבצים למקורם ({skipped} דולגו)": "↩️ {restored} files moved back ({skipped} skipped)",
    "📈 היסטוריית חומרה (24 שעות)": "📈 Hardware history (24 hours)",
    "🔍 חפש בהיסטוריה (שם סקריפט, קובץ, סטטוס, תאריך...)": "🔍 Search the history (script name, file, status, date...)",
    "כהה (Dark)": "Dark",
    "בהיר (Light)": "Light",
    "ניגודיות גבוהה (High-Contrast)": "High contrast",
    "🎨 עיצוב": "🎨 Design",
    "🌐 כללי": "🌐 General",
    "אישור": "OK",
    "ביטול": "Cancel",
    "בודק את המערכת...": "Checking the system...",
    "🔔 עדכון זמין": "🔔 Update Available",
    "⬇️ עדכן עכשיו (git pull + uv sync)": "⬇️ Update now (git pull + uv sync)",
    "חפש בלוג...": "Search the log...",
    "⚡ בודק תוקף אמיתי מול Gemini/Twitch/Discord (שולח בקשות רשת) - לא רץ אוטומטית":
        "⚡ Checks the keys with Gemini/Twitch/Discord (sends network requests) - never runs by itself",
    "🔑 בדוק תוקף Credentials": "🔑 Check credential validity",
    "🔄 גיל המפתחות (מתי כל credential הוחלף לאחרונה) - בלי קריאת רשת:": "🔄 Key age (when each credential was last rotated) - no network call:",
    "עדכון אוטומטי": "Automatic Update",
    "זה ירוץ 'git pull' ואז 'uv sync' על תיקיית הפרויקט הזו. ממשיכים?":
        "This runs 'git pull' and then 'uv sync' in this project's folder. Continue?",
    "מעדכן...": "Updating...",
    "מריץ git pull + uv sync...": "Running git pull + uv sync...",
    "לא מוגדר": "Not configured",
    "2️⃣ בדיקת תקינות המערכת (ffmpeg, GPU, מסד נתונים, שטח דיסק):": "2️⃣ System check (ffmpeg, GPU, database, disk space):",
    "🔔 גרסה חדשה זמינה: {version}": "🔔 A new version is available: {version}",
    "הגרסה המותקנת: {version}": "Installed version: {version}",
    "🔗 פתח את עמוד ההורדה": "🔗 Open the download page",
    "סינון:": "Filter:",
    "גיל לא ידוע (הוגדר ידנית ב-.env, לא דרך הכספת)": "Age unknown (set manually in .env, not through the vault)",
    "ערך חדש...": "New value...",
    "{days} ימים מאז הסבב האחרון": "{days} days since the last rotation",
    "🔄 סבב": "🔄 Rotate",
    "תהליכי ffmpeg/ffprobe יתומים": "Orphaned ffmpeg/ffprobe processes",
    "Credentials מוגדרים (Gemini/Twitch/Discord)": "Credentials configured (Gemini/Twitch/Discord)",
    "מפתח Gemini API": "Gemini API key",
    "קובצי הנתונים ב-data/ (JSON)": "Data files in data/ (JSON)",
    "{n} תהליכים יתומים רצים (PIDs: {pids}) - כנראה תהליך הורה שנסגר/קרס בזמן שה-ffmpeg עדיין רץ":
        "{n} orphaned processes are running (PIDs: {pids}) - their parent process probably closed or crashed while ffmpeg was still running",
    "חסר - זיהוי AI של קליפים, כותרות ו-SEO יעבדו רק בתבנית/שיפוט מקומי. הגדר GEMINI_API_KEY ב-.env או ב-Credential Manager":
        "Missing - AI clip detection, titles and SEO will use only the template or the local model. Set GEMINI_API_KEY in .env or in Credential Manager",
    "{n} קבצים תקינים": "{n} valid files",
    "psutil לא מותקן - הבדיקה מדולגת": "psutil is not installed - the check is skipped",
    "אין תהליכי ffmpeg/ffprobe יתומים": "No orphaned ffmpeg/ffprobe processes",
    "מוגדר": "Configured",
    "תיקיית data/ עוד לא נוצרה - תיווצר בהרצה הראשונה": "The data/ folder does not exist yet - it is created on the first run",
    "קבצים פגומים (לא שונו): {files}": "Damaged files (not changed): {files}",
    "✅ בדיקת תקינות בהפעלה: ffmpeg, מפתח Gemini, שטח בדיסק וקובצי data/ תקינים":
        "✅ Startup check: ffmpeg, the Gemini key, disk space and the data/ files are fine",
    "בדיקת תקינות בהפעלה - נמצאו {n} בעיות:": "Startup check - {n} problems found:",
    "הבדיקה נכשלה: {error}": "The check failed: {error}",
    "מבנה לא צפוי": "Unexpected structure",
    " · נותרו כ-{time}": " · about {time} left",
    'הפרופיל "{name}" נשמר בהצלחה.': 'The profile "{name}" was saved.',
    'הפרופיל "{name}" עודכן בהצלחה.': 'The profile "{name}" was updated.',
    'שם חדש לפרופיל "{name}":': 'New name for the profile "{name}":',
    "קובצי תמונה": "Image files",
    "כל הקבצים": "All files",
}


@lru_cache(maxsize=1)
def field_help_english():
    """המונחים וההסברים של הגדרות הסטודיו: עברית -> אנגלית. הם כתובים ב-video_editor_field_help*.py, לא כאן."""
    from utils.video.video_editor_field_help import FIELD_HELP
    from utils.video.video_editor_field_help_en import FIELD_HELP_EN
    return {he: en for key, texts in FIELD_HELP_EN.items() if key in FIELD_HELP
            for he, en in zip((FIELD_HELP[key].term, FIELD_HELP[key].tooltip), texts)}


def _translate(text):
    english = TRANSLATIONS.get(text) or field_help_english().get(text)
    return from_english(english, active_language()) if english else text


def t(text, /, **kwargs):
    # text מוגדר positional-only (ה-"/") בכוונה: קריאה כמו t("...{text}...", text=x)
    # (תבנית שמכילה placeholder בשם "text") הייתה מתנגשת עם הפרמטר הזה עצמו -
    # "t() got multiple values for argument 'text'" - וקרסה כל קריאה ל-run_task()
    # שעברה דרך update_led_indicator() ב-gui_manager.pyw. positional-only מבטל
    # את ההתנגשות: "..." תמיד נקשר למיקום, וה-kwarg "text=" זורם ל-kwargs בלבד.

    if active_language() != "he":
        text = _translate(text)

    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            pass

    return mark_direction(text)
