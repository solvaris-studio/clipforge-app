# Name: 🔐 העברת סודות ל-Credential Manager
# Name (EN): 🔐 Migrate Secrets to Credential Manager
# Description: מעביר את המפתחות מ-.env ל-Windows Credential Manager, ומצפין את החיבור ליוטיוב ול-TikTok. חזרה: --restore.
# Description (EN): Moves keys from .env to Windows Credential Manager and encrypts the YouTube and TikTok sign-ins. Undo: --restore.
# Concurrency: light
# Safety: modifies

import argparse
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC_DIR = os.path.join(BASE_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

if hasattr(sys.stdout, "reconfigure") and sys.stdout.encoding != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from utils.shared import install_files, protected_file, secrets_vault

ENV_PATH = os.path.join(BASE_DIR, ".env")
ACCOUNT_FILES = [os.path.join(BASE_DIR, name) for name in ("youtube_token.json", "tiktok_cookies.txt")]


def protect():
    if secrets_vault.is_vault_available():
        result = secrets_vault.move_env_secrets(ENV_PATH)
        for name in result["moved"]:
            print(f"✅ הועבר ל-Credential Manager ורוקן מ-.env: {name}")
        for name in result["different"]:
            print(f"⚠️ {name}: בכספת שמור ערך אחר, והוא זה שבשימוש. הערך ב-.env לא שונה - מחק אותו בעצמך אם הוא ישן.")
        if not result["moved"] and not result["different"]:
            print("ℹ️ אין ב-.env מפתחות להעברה.")
    else:
        print("❌ החבילה 'keyring' אינה מותקנת, ולכן המפתחות נשארו ב-.env.")
    for path in ACCOUNT_FILES:
        if os.path.isfile(path):
            protected_file.read_text(path)   # קובץ גלוי מוצפן בקריאה הראשונה
            state = "מוצפן" if protected_file.is_protected(path) else "לא הוצפן"
            print(f"🔐 {os.path.basename(path)}: {state}")


def restore():
    """הדרך חזרה (למשל לפני מעבר לגרסה ישנה): הכל שוב בטקסט גלוי. הכספת לא נמחקת."""
    for name in secrets_vault.restore_env_secrets(ENV_PATH):
        print(f"↩️ נכתב בחזרה ל-.env: {name}")
    for path in ACCOUNT_FILES:
        if os.path.isfile(path) and protected_file.unprotect(path):
            print(f"↩️ {os.path.basename(path)}: שוב קובץ רגיל")
    print("הקבצים יוצפנו שוב בשימוש הבא, אלא אם מוגדר CLIPFORGE_PLAIN_SECRETS=1.")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--restore", action="store_true", help="מחזיר הכל לטקסט גלוי")
    if parser.parse_args(argv).restore:
        restore()
    else:
        protect()
    install_files.sync_default()


if __name__ == "__main__":
    main()
