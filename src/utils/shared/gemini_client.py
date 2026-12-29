# src/utils/shared/gemini_client.py
#
# המקום היחיד שפותח חיבור ל-Gemini. google-genai 3 עבר כברירת מחדל ל-v1, והדגם שלנו (gemini-flash-latest) קיים רק
# ב-v1beta - בלי הקיבוע כל הצעת AI נכשלת ב-404. עובד גם עם google-genai 2.
API_VERSION = "v1beta"


def open_client(api_key):
    from google import genai
    return genai.Client(api_key=api_key, http_options={"api_version": API_VERSION})
