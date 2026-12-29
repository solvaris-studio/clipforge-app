# utils/shared/state.py
import json
import os

from utils.shared import data_paths
from utils.shared.ui_language import LANGUAGES

CONFIG_FILE = data_paths.path(data_paths.CONFIG)
# מנעול חוצה-תהליכים סביב כל קריאה-שינוי-כתיבה של config.json - גם ה-web app
# (web_app.py's _save_raw_config) וגם הבוט כותבים לקובץ הזה, בלי זה שני כותבים בו-זמנים יכולים לדרוס בשקט אחד את השני
# (item: בדיקת באגים מקיפה).
CONFIG_LOCK_FILE = CONFIG_FILE + ".lock"

# מקור אמת יחיד לשם/סוג/ברירת מחדל של כל שדה ב-config.json - load_config() היה
# עושה d.get(key, default) פזור בלי לבדוק טיפוס בכלל, כך ש-config.json פגום
# (למשל ערך מספרי איפה שאמור להיות bool) היה זולג בשקט עמוק לתוך קוד ה-GUI
# ורק שם מתגלה (או לא מתגלה) - במקום כישלון גלוי וברור כבר בשלב הטעינה.
CONFIG_SCHEMA = {
    "folder": ("selected_gameplay_folder", str, ""),
    "nas_folder": ("backup_folder_path", str, ""),
    "night_active": ("night_mode_active", bool, False),
    "webhook": ("discord_webhook_url", str, ""),
    "auto_backup_active": ("auto_backup_active", bool, False),
    "language": ("language", str, "he"),
    "story_cutter_ai_provider": ("story_cutter_ai_provider", str, "gemini"),
    # מאוחסן כ-CSV של שמות-קבצים (לא list) בכוונה - כל ערכי CONFIG_SCHEMA האחרים
    # הם str/bool פשוטים; default=[] משותף היה מסתכן בבאג של אובייקט list אחד
    # ששותף בין כל טעינה/איפוס (כל שינוי היה "דולף" בין הריצות).
    "favorite_scripts": ("favorite_scripts_csv", str, ""),
    # item: תיבת העדפות לכל פרופיל - CSV של שמות-שדות (מפתחות PROFILE_FIELDS),
    # אותו עיקרון בדיוק כמו favorite_scripts_csv למעלה (לא list, מסיבה זהה).
    # נשמר/נטען גם כחלק מ-snapshot של פרופיל (video_editor_profiles.py's
    # PROFILE_FIELDS) - כך שלכל פרופיל אישי יכול להיות סט מועדפים שונה.
    "video_editor_favorite_fields": ("video_editor_favorite_fields", str, ""),
    # item: טור הכרות ראשוני לעורך-העל - נשאר True לצמיתות אחרי שנדחה פעם
    # אחת, כדי שלא יופיע שוב בכל הפעלה (לא state של הסשן הנוכחי בלבד).
    "video_editor_onboarding_seen": ("video_editor_onboarding_seen", bool, False),
    "video_editor_watermark_path": ("video_editor_watermark_path", str, ""),
    "video_editor_watermark_position": ("video_editor_watermark_position", str, "bottom-right"),
    "video_editor_watermark_scale": ("video_editor_watermark_scale", str, "0.15"),
    # "" = בלי מיקום מותאם-אישית (גרירה) - נופל בחזרה ל-video_editor_watermark_position.
    # שני השדות נדרשים ביחד, אותו עיקרון בדיוק כמו --watermark_x/--watermark_y ב-video_editor.py.
    "video_editor_watermark_x": ("video_editor_watermark_x", str, ""),
    "video_editor_watermark_y": ("video_editor_watermark_y", str, ""),
    "video_editor_vertical": ("video_editor_vertical", bool, False),
    "video_editor_target_seconds": ("video_editor_target_seconds", str, "0"),
    "video_editor_keep_audio": ("video_editor_keep_audio", bool, False),
    "video_editor_loudnorm": ("video_editor_loudnorm", bool, False),
    "video_editor_thumbnail": ("video_editor_thumbnail", bool, False),
    "video_editor_codec": ("video_editor_codec", str, "h264"),
    # ריק = כבוי (בלי מחיקת watermark ישן) - ראו my_scripts/video/video_editor.py's
    # --remove_watermark_position. width_fraction/height_fraction נשארים בברירת
    # המחדל של הסקריפט (לא חשופים ב-GUI), אותו עיקרון בדיוק כמו watermark_scale
    # של הוספת watermark - לא כל דגל צריך שדה משלו בממשק.
    "video_editor_remove_watermark_position": ("video_editor_remove_watermark_position", str, ""),
    # 10 האפשרויות שנוספו ל-video_editor.py (item: video editor upgrades) -
    # שדות מספריים כ-str, אותו עיקרון בדיוק כמו video_editor_target_seconds
    # (CTkEntry/StringVar דורשים str, ההמרה לפייתון-מספרי קורית ב-handler
    # ולא כאן) - "" (ריק) משמש "לא הוגדר" עבור trim_duration/loudnorm_target,
    # שני הדגלים היחידים כאן שהם Optional באמת ב-CLI (0 הוא ערך תקף בפני
    # עצמו ל-trim_start, אז לא יכול לשמש גם כ"כבוי").
    "video_editor_watermark_opacity": ("video_editor_watermark_opacity", str, "1.0"),
    "video_editor_smart_crop": ("video_editor_smart_crop", bool, False),
    "video_editor_captions": ("video_editor_captions", bool, False),
    "video_editor_captions_translate": ("video_editor_captions_translate", bool, False),
    "video_editor_blur_background": ("video_editor_blur_background", bool, False),
    "video_editor_trim_start": ("video_editor_trim_start", str, "0"),
    "video_editor_trim_duration": ("video_editor_trim_duration", str, ""),
    "video_editor_trim_silence": ("video_editor_trim_silence", bool, False),
    "video_editor_denoise": ("video_editor_denoise", bool, False),
    "video_editor_sharpen": ("video_editor_sharpen", bool, False),
    "video_editor_loudnorm_target": ("video_editor_loudnorm_target", str, ""),
    # השדות שנוספו ב"שדרוג הענקי" (צבע/HDR, תנועה, אודיו, פילטרים ויזואליים,
    # עיצוב כתוביות) - לא כולל smooth_fps (דורש --fps מפורש, ששום שדה לא
    # חושף בכלל ב-GUI) ולא chromakey-similarity/blend (כיוונון עדין, אותו
    # עיקרון "לא כל דגל צריך שדה" כמו watermark_scale/remove_watermark_width_fraction).
    # ריק = שמירת קצב הפריימים המקורי של כל קובץ (item: שימור FPS מקורי כברירת
    # מחדל) - לא נשמר ב-video_editor_lut_path/וכו' למעלה כי זה קדם להם
    # (שדרוג ה-FPS/HDR המקורי), נוסף כאן בנפרד רק כש-UI parity התבקש בשבילו.
    "video_editor_fps": ("video_editor_fps", str, ""),
    "video_editor_lut_path": ("video_editor_lut_path", str, ""),
    "video_editor_auto_levels": ("video_editor_auto_levels", bool, False),
    "video_editor_noise_gate": ("video_editor_noise_gate", bool, False),
    "video_editor_remove_mid_silence": ("video_editor_remove_mid_silence", bool, False),
    "video_editor_stabilize": ("video_editor_stabilize", bool, False),
    "video_editor_chromakey": ("video_editor_chromakey", bool, False),
    "video_editor_chromakey_color": ("video_editor_chromakey_color", str, "0x00FF00"),
    "video_editor_chromakey_bg_color": ("video_editor_chromakey_bg_color", str, "0x000000"),
    "video_editor_caption_font": ("video_editor_caption_font", str, "Arial"),
    "video_editor_caption_font_size": ("video_editor_caption_font_size", str, "16"),
    "video_editor_caption_color": ("video_editor_caption_color", str, "#FFFFFF"),
    "video_editor_caption_position": ("video_editor_caption_position", str, "bottom"),
    "video_editor_preserve_resolution": ("video_editor_preserve_resolution", bool, False),
    "video_editor_no_suffix": ("video_editor_no_suffix", bool, False),
    "video_editor_number_videos": ("video_editor_number_videos", bool, False),
    "video_editor_number_prefix": ("video_editor_number_prefix", str, "Clip"),
    # "" = "לא הוגדר" (ממשיך מהמספר האחרון שנשמר ב-data/video_editor_counter.txt),
    # אותו עיקרון בדיוק כמו video_editor_trim_duration/video_editor_loudnorm_target.
    "video_editor_number_start": ("video_editor_number_start", str, ""),
    "video_editor_parallel": ("video_editor_parallel", str, "1"),
    # "" = אוטומטי (נבדק בפועל בתחילת הריצה, ראו --max-concurrent-nvenc), אותו
    # עיקרון בדיוק כמו video_editor_number_start.
    "video_editor_max_concurrent_nvenc": ("video_editor_max_concurrent_nvenc", str, ""),
    "video_editor_effort": ("video_editor_effort", str, "high"),
    "video_editor_container": ("video_editor_container", str, "mp4"),
    "video_editor_output_template": ("video_editor_output_template", str, ""),
    "video_editor_validate_only": ("video_editor_validate_only", bool, False),
    "video_editor_notify_per_file": ("video_editor_notify_per_file", bool, False),
    "video_editor_export_report": ("video_editor_export_report", str, ""),
    "timelapse_target_seconds": ("timelapse_target_seconds", str, "60"),
    # ברירת מחדל True (בניגוד ל---keep-audio של timelapse_maker.py עצמו, שכבוי
    # כברירת מחדל בשורת הפקודה) - כי בלי אינדיקציה כלשהי ב-GUI, משתמש שמריץ
    # את הסקריפט הזה מקבל תוצר שקט לגמרי בלי שום רמז למה, ובלי דרך לשנות את
    # זה מהממשק (הדגל היה קיים רק ב-CLI). ה-GUI הוא הדרך היחידה שרוב המשתמשים
    # בפרויקט הזה בפועל מריצים סקריפטים, אז ברירת המחדל שלו צריכה לשקף את
    # הציפייה הסבירה (יש סאונד), עם אפשרות כיבוי למי שמעדיף שקט.
    "timelapse_keep_audio": ("timelapse_keep_audio", bool, True),
}


class AppState:
    """ההגדרות שהסקריפטים והתרגומים קוראים מ-config.json: עותק בזיכרון, נטען פעם אחת. הדפדפן קורא וכותב את הקובץ עצמו."""

    def __init__(self):
        self.reset_to_defaults()
        self.load_config()

    def reset_to_defaults(self):
        for attr_name, _expected_type, default in CONFIG_SCHEMA.values():
            setattr(self, attr_name, default)

    def load_config(self):
        if not os.path.exists(CONFIG_FILE):
            return
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            for json_key, (attr_name, expected_type, default) in CONFIG_SCHEMA.items():
                value = d.get(json_key, default)
                # isinstance(True, int) הוא True בפייתון (bool הוא תת-מחלקה של int), לכן bool נבדק במפורש
                if not isinstance(value, expected_type) or (expected_type is str and isinstance(value, bool)):
                    print(f"[state] '{json_key}' ב-config.json הוא {type(value).__name__}, ציפינו {expected_type.__name__} - חוזר לברירת מחדל ({default!r}).")
                    value = default
                setattr(self, attr_name, value)
            if self.language not in LANGUAGES:
                print(f"[state] 'language' לא מוכר ({self.language!r}) - חוזר ל-'he'.")
                self.language = "he"
        except Exception as e:
            print(f"[state] שגיאה בטעינת config.json: {e}")


state = AppState()
