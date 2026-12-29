# utils/shared/rtl_layout.py
#
# Tkinter/customtkinter אין להם שום מודעות ל-RTL: pack(side="right") ו-
# grid(column=i) מתייחסים תמיד ל"ימין"/"עמודה i" הגיאומטריים הקבועים, בלי
# קשר לכיוון השפה. עד כה כל תיקון RTL (סדר מילים בטקסט, סדר כרטיסיות)
# היה טלאי ידני נקודתי במקום שהתגלה בו באג. שני helpers קטנים כאן נותנים
# לקוד GUI *חדש* לתאר כיוון לוגי ("start"/"end", בדיוק כמו flex-start/
# flex-end ב-CSS) במקום left/right קשיח - כך שהוא RTL-נכון מאליו לפי
# state.language, בלי לחשב ידנית "מה ההפך" בכל מקום. קוד קיים שכבר תוקן
# ידנית (anchor="e" וכו') לא צריך להשתנות - זה כלי לעבודה הבאה.

from utils.shared.state import state
from utils.shared.ui_language import RTL_LANGUAGES


def is_rtl():
    return state.language in RTL_LANGUAGES


def rtl_side(logical_side):
    """ממיר צד לוגי ("start"/"end") לצד pack() פיזי (left/right) לפי כיוון
    השפה - בעברית ובערבית start=right, end=left; בשאר השפות להפך.
    "left"/"right" ממשי עובר כמו שהוא בלי שינוי, לנוחות קריאה."""
    if logical_side == "start":
        return "right" if is_rtl() else "left"
    if logical_side == "end":
        return "left" if is_rtl() else "right"
    return logical_side


def rtl_column(index, total_columns):
    """ממיר אינדקס עמודה לוגי (0 = start, קרוב לתחילת הקריאה) לאינדקס grid()
    פיזי, לפי כיוון השפה וסך העמודות בשורה."""
    if not is_rtl():
        return index
    return total_columns - 1 - index
