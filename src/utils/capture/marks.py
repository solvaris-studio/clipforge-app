# utils/capture/marks.py
#
# 28.12.2026 (2.5): רגעים שסומנו במקש קיצור בזמן הקלטה. נשמרים ליד ההקלטה ("<שם>.marks.json", שניות מתחילת הקובץ), ומשם
# הם נכנסים להצעת הפרקים ול"הקלטה ארוכה לכמה שורטס" (routes/moments.py, my_scripts/video/long_to_shorts.py).
import json
import math
import os
from typing import Any, List, Sequence

from utils.shared.atomic_write import atomic_write_json

SUFFIX = ".marks.json"
MAX_MARKS = 500


def marks_path(video: str) -> str:
    """לפי השם בלי הסיומת: ה-MKV של ההקלטה וה-MP4 שנוצר ממנו חולקים את אותו קובץ."""
    return os.path.splitext(video)[0] + SUFFIX


def clean(values: Any) -> List[float]:
    seconds = set()
    for value in values if isinstance(values, (list, tuple)) else ():
        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0:
            seconds.add(round(float(value), 2))
    return sorted(seconds)[:MAX_MARKS]


def write(video: str, seconds: Sequence[float]) -> None:
    atomic_write_json(marks_path(video), {"version": 1, "marks": clean(list(seconds))})


def read(video: str) -> List[float]:
    try:
        with open(marks_path(video), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    return clean(data.get("marks")) if isinstance(data, dict) else []
