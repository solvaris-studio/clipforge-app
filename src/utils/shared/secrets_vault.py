# utils/shared/secrets_vault.py
#
# שכבת סודות שמעדיפה את Windows Credential Manager (דרך keyring) על פני .env
# בטקסט גלוי, ונופלת חזרה ל-.env אם המפתח לא נמצא ב-vault - כדי שהמעבר יהיה
# הדרגתי ולא שובר כלום למי שעדיין לא מיגר.

import os
import tempfile

try:
    import keyring
except ImportError:
    keyring = None  # type: ignore[assignment]

from utils.shared.credential_rotation import record_rotation

SERVICE_NAME = "RocketLauncher"
# מה שב-.env הוא סוד ממש (לא STEAM_ID או שם ערוץ) - רק אלה מוצעים להעברה
SECRET_KEYS = ("GEMINI_API_KEY", "DISCORD_TOKEN", "TWITCH_CLIENT_ID", "TWITCH_CLIENT_SECRET", "OBS_WEBSOCKET_PASSWORD", "STEAM_API_KEY")


def default_env_path():
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), ".env")


def load_project_env(env_path=None):
    """טוען את .env של הפרויקט ל-os.environ (בלי לדרוס משתנים שכבר מוגדרים). סקריפטים (story_cutter,
    title_generator) כבר עושים זאת בעצמם, אבל תהליך שרת הדפדפן לא - ולכן בדיקת התקינות/ה-credentials בשרת
    הראו "חסר" למפתח שנמצא ב-.env. נקרא פעם אחת בעליית השרת. מחזיר True אם הקובץ נמצא."""
    from dotenv import load_dotenv

    path = env_path or default_env_path()
    if not os.path.isfile(path):
        return False
    load_dotenv(path, override=False)
    return True


def get_secret(key, default=""):
    """שולף מ-Windows Credential Manager קודם, ואם לא נמצא - ממשתני הסביבה (.env)."""
    if keyring:
        try:
            value = keyring.get_password(SERVICE_NAME, key)
            if value:
                return value
        except Exception as e:
            print(f"[secrets_vault] שגיאה בקריאה מ-Credential Manager עבור {key}: {e}")
    return os.environ.get(key, default)


def set_secret(key, value):
    """שומר סוד ב-Windows Credential Manager (מוצפן ע"י המערכת). מסמן גם
    (item: key-age tracking) את הרגע הזה כ"סבב אחרון" עבור key - כל שמירה
    בפועל דרך הפונקציה הזו (הגירה חד-פעמית, או סבב עתידי מהממשק) מעדכנת את
    הגיל, בלי שהקורא יצטרך לזכור לעשות זאת בעצמו."""
    if not keyring:
        raise RuntimeError("החבילה 'keyring' אינה מותקנת - לא ניתן לשמור ל-Credential Manager")
    keyring.set_password(SERVICE_NAME, key, value)
    record_rotation(key)


def delete_secret(key):
    if not keyring:
        return
    try:
        keyring.delete_password(SERVICE_NAME, key)
    except Exception:
        pass


def _env_values(env_path):
    from dotenv import dotenv_values
    return {k: v for k, v in dotenv_values(env_path).items() if v} if os.path.isfile(env_path) else {}


def plain_secrets(env_path=None):
    """שמות הסודות שכתובים בטקסט גלוי ב-.env (שמות בלבד)."""
    values = _env_values(env_path or default_env_path())
    return [name for name in SECRET_KEYS if values.get(name)]


def move_env_secrets(env_path=None):
    """28.12.2026 (2.5): מעביר את הסודות מ-.env ל-Credential Manager ומרוקן את הערך שלהם בקובץ (השורה עצמה, ההערות ושאר
    ההגדרות נשארות). ערך נמחק מהקובץ רק אחרי שנקרא בחזרה מהכספת. סוד ששמור בכספת עם ערך אחר נשאר ב-.env ומדווח
    ב-"different": הכספת קודמת, ולכן הערך ב-.env ממילא לא בשימוש, והמשתמש מחליט מה לעשות איתו."""
    path = env_path or default_env_path()
    values, moved, different = _env_values(path), [], []
    if not keyring:
        raise RuntimeError("החבילה 'keyring' אינה מותקנת - לא ניתן לשמור ל-Credential Manager")
    for name in plain_secrets(path):
        stored = keyring.get_password(SERVICE_NAME, name)
        if stored and stored != values[name]:
            different.append(name)
            continue
        if not stored:
            set_secret(name, values[name])
        if keyring.get_password(SERVICE_NAME, name) == values[name]:
            moved.append(name)
    if moved:
        _rewrite_env(path, {name: "" for name in moved})
    return {"moved": moved, "different": different}


def restore_env_secrets(env_path=None):
    """הדרך חזרה: כותב ל-.env את הסודות שבכספת, במקום שורות ריקות או כשורות חדשות. הכספת לא משתנה."""
    path = env_path or default_env_path()
    values = _env_values(path)
    found = {}
    for name in SECRET_KEYS:
        stored = keyring.get_password(SERVICE_NAME, name) if keyring else None
        if stored and not values.get(name):
            found[name] = stored
    if found:
        _rewrite_env(path, found)
    return list(found)


def _rewrite_env(path, changes):
    """משנה רק את השורות של changes (שם -> ערך), ומחליף את הקובץ בבת אחת."""
    from dotenv import set_key
    folder = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".env.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as out:
            if os.path.isfile(path):
                with open(path, "rb") as f:
                    out.write(f.read())
        for name, value in changes.items():
            set_key(tmp, name, value, quote_mode="auto" if value else "never")
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def is_vault_available():
    return keyring is not None
