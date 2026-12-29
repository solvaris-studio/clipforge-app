# utils/shared/ui_catalog.py
#
# 28.12.2026 (2.5): שפות הממשק בדפדפן. המקור עברית, web/i18n/en.json הוא האנגלית, וכל שפה נוספת היא קובץ אחד -
# web/i18n/<code>.json: {"strings": {"<הטקסט באנגלית>": "<התרגום>"}}. המפתח הוא האנגלית, כדי שמי שמתרגם לא יצטרך עברית,
# וכדי שאותו קובץ ישמש גם את הטקסטים של השרת (dataviz/i18n_en.py, video_editor_field_help_en.py). מה שחסר מוצג באנגלית.
# שפה בלי קובץ לא מוצעת. מצב התרגום ותבנית להשלמה: dev/i18n_status.py. האפליקציה השולחנית (i18n.py) ושמות הסקריפטים
# (script_metadata.py) מתורגמים מאותם קבצים.
import json
import os
import re
from functools import lru_cache
from typing import Any, Dict, List, NamedTuple, Set, Tuple

I18N_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "entrypoints", "web", "i18n")

SCRIPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "my_scripts")


class Language(NamedTuple):
    code: str
    name: str        # בשפה עצמה
    dir: str         # rtl / ltr
    locale: str      # לתאריכים בדפדפן
    machine: bool    # תורגם ב-AI - המסך אומר את זה ומזמין תיקונים


LANGUAGES = (
    Language("he", "עברית", "rtl", "he-IL", False),
    Language("en", "English", "ltr", "en-GB", False),
    Language("es", "Español", "ltr", "es-ES", True),
    Language("pt-BR", "Português (Brasil)", "ltr", "pt-BR", True),
    Language("de", "Deutsch", "ltr", "de-DE", True),
    Language("ru", "Русский", "ltr", "ru-RU", True),
    Language("ar", "العربية", "rtl", "ar-u-nu-latn", True),
)
_PLACEHOLDER = re.compile(r"\$\d+|\{\w*\}")
_ICON = re.compile(r"(?:(?:\d\ufe0f\u20e3|[^\w\s\x00-\x7f·]+)\s+)+")   # סמלים בתחילת הטקסט, עם הרווח שאחריהם
_APP_PATH = re.compile(r"(?<![/\w])(?:workspace|data)/[\w/]*\w|\bmy_scripts\b")   # נתיבים שהטקסט מפנה אליהם


def _file(code: str) -> str:
    return os.path.join(I18N_DIR, f"{code}.json")


def available() -> List[Language]:
    return [lang for lang in LANGUAGES if lang.code == "he" or os.path.isfile(_file(lang.code))]


def normalize(code: object) -> str:
    """הקוד אם זו שפה שיש לה תרגום, אחרת עברית (המקור). רשימה סגורה - הקוד מגיע מהבקשה ונכנס לשם קובץ."""
    return next((lang.code for lang in available() if lang.code == code), "he")


def base(code: object) -> str:
    """השפה לתוכן שקיים רק בעברית ובאנגלית (נתונים מהקטלוג, פרק חדש): אנגלית לכל שפה שאינה עברית."""
    return "he" if normalize(code) == "he" else "en"


@lru_cache(maxsize=8)
def _read(path: str, stamp: int) -> Dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _load(code: str) -> Dict[str, Any]:
    path = _file(code)
    return _read(path, os.stat(path).st_mtime_ns)


def _strings(code: str) -> Dict[str, str]:
    return _load(code)["strings"] if normalize(code) not in ("he", "en") else {}


def split_icon(text: str) -> Tuple[str, str]:
    """("🎨 ", "Design") - האפליקציה השולחנית שמה סמל לפני הטקסט, ובקובץ השפה הוא נשמר בלי הסמל (אותו מפתח כמו בדפדפן)."""
    icon = _ICON.match(text)
    return (icon.group(), text[icon.end():]) if icon else ("", text)


def from_english(text: str, code: str) -> str:
    strings = _strings(code)
    icon, core = split_icon(text)
    return strings.get(text) or (icon + strings[core] if core in strings else text)


def ui_strings(code: str) -> Dict[str, Any]:
    """המילון שהדף מקבל, במבנה של en.json: מהעברית לשפה, ובאנגלית במה שעוד לא תורגם."""
    english, strings = _load("en"), _strings(code)
    return {**english, "exact": {source: strings.get(text, text) for source, text in english["exact"].items()},
            "patterns": [[source, strings.get(text, text)] for source, text in english["patterns"]]}


def field_help(code: str) -> Dict[str, Any]:
    """המונחים וההסברים של הגדרות הסטודיו."""
    from utils.video.video_editor_field_help_en import CATEGORY_TITLES_EN, FIELD_HELP_EN
    return {"fields": {key: {"term": from_english(term, code), "tooltip": from_english(tip, code)} for key, (term, tip) in FIELD_HELP_EN.items()},
            "categories": {key: from_english(title, code) for key, title in CATEGORY_TITLES_EN.items()}}


def desktop_strings() -> List[str]:
    """הטקסטים של האפליקציה השולחנית: הטבלה של i18n.py, והשם והתיאור שבראש כל סקריפט ב-my_scripts."""
    from utils.shared.i18n import TRANSLATIONS
    texts = list(TRANSLATIONS.values())
    for folder, _, names in sorted(os.walk(SCRIPTS_DIR)):
        for name in sorted(n for n in names if n.endswith(".py")):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                texts += re.findall(r"^# (?:Name|Description) \(EN\): *(.+?)\s*$", "".join(f.readlines()[:12]), re.M)
    return [split_icon(text)[1] for text in texts]


def source_strings() -> List[str]:
    """כל הטקסטים באנגלית שצריך לתרגם, פעם אחת כל אחד. בלי טקסט שאין בו אף אות (מספרים, סימנים)."""
    from dataviz.i18n_en import EN
    english, help_en = _load("en"), field_help("en")
    texts = [*english["exact"].values(), *(text for _, text in english["patterns"]), *EN.values(), *help_en["categories"].values(),
             *(text for field in help_en["fields"].values() for text in field.values()), *desktop_strings()]
    return [text for text in dict.fromkeys(texts) if re.search(r"[A-Za-z]", _PLACEHOLDER.sub("", text))]


def problems(code: str) -> List[str]:
    """מה לא תקין בקובץ של שפה: מפתח שכבר לא קיים, תרגום ריק או עם עברית, מציין ($1, {name}) שחסר או נוסף, או נתיב של
    תיקייה באפליקציה שתורגם (workspace/recordings -> workspace/Aufnahmen: אין תיקייה כזו)."""
    known: Set[str] = set(source_strings())
    found = []
    for source, text in _strings(code).items():
        if source not in known:
            found.append(f"לא קיים יותר: {source!r}")
        elif not text.strip() or re.search("[\u0590-\u05ff]", text):
            found.append(f"ריק או בעברית: {source!r}")
        elif sorted(_PLACEHOLDER.findall(source)) != sorted(_PLACEHOLDER.findall(text)):
            found.append(f"המציינים לא זהים: {source!r} -> {text!r}")
        elif any(path not in text for path in _APP_PATH.findall(source)):
            found.append(f"נתיב שתורגם: {source!r} -> {text!r}")
    return found
