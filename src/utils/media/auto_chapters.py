# utils/media/auto_chapters.py
#
# 28.12.2026 (2.5): הצעת פרקים לסרטון: אחרי קטע שקט, בחילוף סצנה, ולפני רגע חזק (moment_finder). זו הצעה שנכנסת לשדה
# "פרקים" ונערכת שם - בלי AI ובלי רשת. הזמנים בפלט: אחרי החיתוך, הטווחים שהוסרו והמהירות (האינטרו נוסף ברינדור).
from typing import Any, Dict, List, Sequence, Tuple

from utils.media.moment_finder import find_moments
from utils.video.highlight_detect import CHUNK_MS

MIN_DURATION = 60.0          # קצר מזה - אין מה לחלק
MIN_GAP = 10.0               # YouTube: כל פרק לפחות 10 שניות
SECONDS_PER_CHAPTER = 150.0
MIN_CHAPTERS, MAX_CHAPTERS = 3, 12
QUIET_BELOW_AVERAGE_DB = 12.0
QUIET_SECONDS = 1.5
MARK_LEAD_SECONDS = 25.0     # רגע שסומן במקש: הפרק מתחיל בגבול טבעי עד כאן לפניו
NEAR_SECONDS = 3.0           # שקט וחילוף סצנה קרובים הם אותו גבול


def _quiet_ends(levels: Sequence[float], average: float, step: float) -> List[Tuple[float, float]]:
    """(הסוף של כל קטע שקט, האורך שלו)."""
    found, start = [], None
    for i, level in enumerate(levels):
        if level < average - QUIET_BELOW_AVERAGE_DB:
            start = i if start is None else start
        elif start is not None:
            if (i - start) * step >= QUIET_SECONDS:
                found.append((i * step, (i - start) * step))
            start = None
    return found


def kept_timeline(levels: Sequence[float], cuts: Sequence[float], trim_start: float = 0.0, trim_duration: float = 0.0,
                  removed: Sequence[Sequence[float]] = ()) -> Tuple[List[float], List[float]]:
    """העוצמות וחילופי הסצנה של מה שנשאר בפלט, ברצף. removed - בזמן שאחרי החיתוך, כמו --remove-ranges."""
    step = CHUNK_MS / 1000.0
    ranges = [(float(a), float(b)) for a, b in removed]

    def kept(t: float) -> bool:
        local = t - trim_start
        return local >= 0 and (not trim_duration or local < trim_duration) and not any(a <= local < b for a, b in ranges)
    position, out, count = [], [], 0
    for i, level in enumerate(levels):
        position.append(count)
        if kept(i * step):
            out.append(level)
            count += 1
    moved = [round(position[int(cut / step)] * step, 2) for cut in cuts if int(cut / step) < len(position) and kept(cut)]
    return out, moved


def suggest(levels: Sequence[float], cuts: Sequence[float], speed: float = 1.0, marked: Sequence[float] = ()) -> List[Dict[str, Any]]:
    """[{"start": שניות בפלט, "kind": "start" / "moment" / "part"}], או [] כשאין לפי מה לחלק.
    marked: רגעים שסומנו בזמן ההקלטה - לכל אחד יש פרק, גם מעבר למספר הרגיל."""
    step = CHUNK_MS / 1000.0 / (speed or 1.0)
    duration = len(levels) * step
    if duration < MIN_DURATION:
        return []
    average = sum(levels) / len(levels)
    target = max(MIN_CHAPTERS, min(MAX_CHAPTERS, round(duration / SECONDS_PER_CHAPTER)))
    ideal = duration / target
    gap = max(MIN_GAP, ideal * 0.5)
    marks = [[t, 1.0 + min(2.0, length / 3.0), "part"] for t, length in _quiet_ends(levels, average, step)]
    for cut in (c / (speed or 1.0) for c in cuts):
        near = next((m for m in marks if abs(m[0] - cut) <= NEAR_SECONDS), None)
        if near is None:
            marks.append([cut, 1.0, "part"])
        elif near[1] < 4.0:
            near[1] = min(4.0, near[1] + 1.0)
    for moment in find_moments(levels, average, duration, count=target, chunk_ms=CHUNK_MS / (speed or 1.0)):   # type: ignore[arg-type]
        # הפרק מתחיל בגבול טבעי שלפני הרגע, אם יש כזה
        before = [m for m in marks if m[0] <= moment.peak and moment.start - 10 <= m[0]]
        if before:
            best = max(before, key=lambda m: m[1])
            best[1], best[2] = best[1] + 1.5, "moment"
        else:
            marks.append([moment.start, 2.0, "moment"])
    chosen: List[List[Any]] = [[0.0, 0.0, "start"]]
    for at in sorted(m / (speed or 1.0) for m in marked):
        before = [m for m in marks if at - MARK_LEAD_SECONDS <= m[0] <= at]
        start = max(before, key=lambda m: m[1])[0] if before else max(0.0, at - MIN_GAP)
        if start - chosen[-1][0] >= MIN_GAP and duration - start >= MIN_GAP:
            chosen.append([start, 10.0, "moment"])
    while len(chosen) < target:
        free = [m for m in marks if duration - m[0] >= gap and all(abs(m[0] - c[0]) >= gap for c in chosen)]
        if not free:
            break
        # משקל הגבול, ועוד בונוס למקום שרחוק מהפרקים שכבר נבחרו - שלא יתקבצו כולם בהתחלה
        chosen.append(max(free, key=lambda m: (m[1] + 1.5 * min(1.0, min(abs(m[0] - c[0]) for c in chosen) / ideal), -m[0])))
    if len(chosen) < 2:
        return []
    return [{"start": round(t, 1), "kind": kind} for t, _weight, kind in sorted(chosen, key=lambda m: m[0])]
