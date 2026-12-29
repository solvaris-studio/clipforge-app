# utils/media/moment_finder.py
#
# 16.11.2026 (ClipForge 2.0): "קליפ ארוך לכמה שורטס" - הרגעים הכי חזקים בהקלטה ארוכה או VOD. אותו מדד כמו "זהה הייליטס"
# (utils/video/highlight_detect.py: עוצמת שמע בנתחים של 100ms, סף = ממוצע + offset), אבל במקום טווחים לשמירה - N חלונות
# באורך של Short, שלא חופפים, מהחזק לחלש. השיא יושב ב-70% מהחלון (הבנייה לפניו, התגובה אחריו).
# 17.11.2026 (2.0.1): בהקלטה רועשת (ממוצע מעל -18dBFS) שום נתח לא יכול לעבור "ממוצע + 18dB", ולא נמצא אף רגע. כשהסף לא
# מניב כלום - כל נתח שעובר את חצי הדרך (ב-dB) מהחציון לשיא החזק ביותר, בתנאי שהשיא בולט 6dB מעל החציון (קובץ שטוח נשאר
# בלי רגעים). בשוויון - המוקדם קודם.
import json
import math
import os
from typing import Any, Dict, List, NamedTuple, Sequence

from utils.video.highlight_detect import CHUNK_MS, DEFAULT_THRESHOLD_OFFSET_DB


LOUD_FALLBACK_MIN_DB = 6.0   # השיא החזק צריך לבלוט לפחות ככה מעל החציון


class Moment(NamedTuple):
    start: float
    end: float
    peak: float      # שניות מתחילת הקובץ
    score: float     # dB מעל הממוצע

    @property
    def peak_in_clip(self) -> float:
        return self.peak - self.start


def find_moments(chunk_dbfs: Sequence[float], average_dbfs: float, duration: float, count: int = 5, length: float = 30.0,
                 threshold_offset_db: float = DEFAULT_THRESHOLD_OFFSET_DB, chunk_ms: int = CHUNK_MS,
                 peak_position: float = 0.7) -> List[Moment]:
    """עד count רגעים באורך length (קצר יותר אם הקובץ קצר), לפי סדר הזמן. נתח מעל הסף = מועמד; בוחרים מהחזק לחלש,
    ומדלגים על מועמד שהחלון שלו חופף לחלון שכבר נבחר."""
    if duration <= 0 or count <= 0:
        return []
    length = min(length, duration)
    threshold = average_dbfs + threshold_offset_db
    if chunk_dbfs and max(chunk_dbfs) <= threshold:
        top, middle = max(chunk_dbfs), sorted(chunk_dbfs)[len(chunk_dbfs) // 2]
        if top - middle < LOUD_FALLBACK_MIN_DB:
            return []
        threshold = (top + middle) / 2
    candidates = sorted(((value, i * chunk_ms / 1000.0) for i, value in enumerate(chunk_dbfs) if value > threshold),
                        key=lambda item: (-item[0], item[1]))
    chosen: List[Moment] = []
    for value, peak in candidates:
        start = min(max(0.0, peak - length * peak_position), duration - length)
        end = start + length
        if any(start < m.end and m.start < end for m in chosen):
            continue
        chosen.append(Moment(round(start, 2), round(end, 2), round(peak, 2), round(value - average_dbfs, 1)))
        if len(chosen) == count:
            break
    return sorted(chosen, key=lambda m: m.start)


MARK_POSITION = 0.8   # לוחצים על המקש אחרי שהרגע קרה - רוב הקליפ לפני הסימון


def marked_moments(marks: Sequence[float], chunk_dbfs: Sequence[float], average_dbfs: float, duration: float, length: float = 30.0,
                   chunk_ms: int = CHUNK_MS) -> List[Moment]:
    """קליפ לכל רגע שסומן בזמן ההקלטה (utils/capture/marks.py). השיא הוא הנתח החזק בקליפ; בלי שמע - הסימון עצמו.
    סימון שהקליפ שלו חופף לקודם מדולג."""
    if duration <= 0:
        return []
    length = min(length, duration)
    chosen: List[Moment] = []
    for mark in sorted(m for m in marks if 0 <= m <= duration):
        start = min(max(0.0, mark - length * MARK_POSITION), duration - length)
        if chosen and start < chosen[-1].end:
            continue
        first = int(start * 1000 / chunk_ms)
        window = chunk_dbfs[first:int((start + length) * 1000 / chunk_ms)]
        peak, score = mark, 0.0
        if window:
            top = max(range(len(window)), key=window.__getitem__)
            peak, score = (first + top) * chunk_ms / 1000.0, max(0.0, window[top] - average_dbfs)
        chosen.append(Moment(round(start, 2), round(start + length, 2), round(min(max(peak, start), start + length), 2), round(score, 1)))
    return chosen


def with_marked(marked: Sequence[Moment], found: Sequence[Moment], count: int) -> List[Moment]:
    """כל מה שסומן, ועוד הרגעים החזקים שלא חופפים לו עד count."""
    free = [m for m in found if not any(m.start < k.end and k.start < m.end for k in marked)]
    extra = sorted(free, key=lambda m: -m.score)[:max(0, count - len(marked))]
    return sorted([*marked, *extra], key=lambda m: m.start)


MAX_PICKS = 200


def parse_picks(value: Any) -> Dict[str, List[Moment]]:
    """הרגעים שהמשתמש בחר לפני הרינדור: {"שם קובץ": [[התחלה, סוף, שיא, ציון], ...]} (או JSON שלו) -> Moment לכל קובץ.
    פריט לא תקין מדולג; שם עם תיקייה לא מתקבל."""
    try:
        data = json.loads(value) if isinstance(value, str) else value
    except ValueError:
        return {}
    picks: Dict[str, List[Moment]] = {}
    count = 0
    for name, items in (data.items() if isinstance(data, dict) else ()):
        if not isinstance(name, str) or not name or name != os.path.basename(name) or not isinstance(items, list):
            continue
        for item in items:
            try:
                start, end, peak, score = (float(number) for number in item)
            except (TypeError, ValueError):
                continue
            if not all(math.isfinite(n) for n in (start, end, peak, score)) or start < 0 or not 1 <= end - start <= 180 or count >= MAX_PICKS:
                continue
            count += 1
            picks.setdefault(name, []).append(Moment(start, end, min(max(peak, start), end), score))
    return {name: sorted(items) for name, items in picks.items()}
