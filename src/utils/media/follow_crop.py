# utils/media/follow_crop.py
#
# 28.12.2026 (2.5): חיתוך לאורך שעוקב אחרי הפעולה. smart_crop.py מחשב היסט אחד לכל הסרטון, ולכן כשהפעולה עוברת מצד לצד
# (או כשיש מעבר סצנה) היא יוצאת מהמסגרת. כאן:
#   - sample: פענוח אחד של הקטע ב-ffmpeg. דוגם 4 פעמים בשנייה את מרכז התזוזה (או הפנים, YuNet), ומאותו פענוח גם מעברי הסצנה.
#   - plan: טהור. בתוך כל סצנה המסגרת עומדת עד שהפעולה יוצאת מה-DEADBAND, ואז עוברת אליה בתנועה רכה. במעבר סצנה - קפיצה
#     נקייה באותו פריים, בלי פאן.
#   - crop_filter: טהור. crop לפי t, ביחידות יחסיות (iw/ih), כך שהוא נכון גם אחרי הקטנה מוקדמת על הכרטיס.
# המסלול הוא רשימת [שניות בזמן המקור, מרכז x בחלק מהרוחב]. המשתמש יכול לתקן אותו לקליפ אחד (crop_path ב-batch overrides).
# כל כשל = None, והקורא נשאר עם החיתוך הקודם.
import hashlib
import json
import os
import re
import subprocess
import tempfile
from statistics import median
from typing import Any, List, Optional, Sequence, Tuple

from utils.shared import data_paths
from utils.shared.atomic_write import atomic_write_json
from utils.shared.subprocess_flags import NO_WINDOW_FLAGS

Key = Tuple[float, float]              # (שניות, מרכז x)

SAMPLE_FPS = 4.0
MOTION_SIZE = (160, 90)
FACE_WIDTH = 480
SCENE_THRESHOLD = 0.3
MOTION_LEVEL = 25                      # הפרש בהירות שנחשב תזוזה, כמו ב-smart_crop
MIN_MOVING = 0.0015                    # פחות מזה מהתמונה = רעש
MAX_MOVING = 0.6                       # יותר מזה = המצלמה עצמה זזה (משחק מגוף ראשון), אין "צד" לעקוב אחריו
DEADBAND = 0.07                        # חלק מרוחב התמונה
PAN_SECONDS = 0.7
MAX_PAN_SECONDS = 2.0
SMOOTH_SAMPLES = 5
MAX_KEYS = 240                         # עדיין הרבה מתחת לגבול של 32K תווים לשורת פקודה
CACHE_VERSION = 1
CACHE_FILES = 500


def _frame_size(mode: str, width: int, height: int) -> Tuple[int, int]:
    if mode == "face":
        return FACE_WIDTH, max(2, int(round(FACE_WIDTH * height / width / 2)) * 2)
    return MOTION_SIZE


def _motion_center(previous: Any, frame: Any) -> Optional[float]:
    import numpy as np
    moving = np.abs(frame.astype(np.int16) - previous.astype(np.int16)) > MOTION_LEVEL
    columns = moving.sum(axis=0)
    total = int(columns.sum())
    if not MIN_MOVING * moving.size <= total <= MAX_MOVING * moving.size:
        return None
    # חציון ולא ממוצע: שעון או מד שמתחלף בפינה לא מושך את המסגרת
    return float(np.searchsorted(np.cumsum(columns), total / 2) + 0.5) / moving.shape[1]


def sample(path: str, start: float, duration: float, ffmpeg_exe: str, width: int, height: int, mode: str = "motion",
           timeout: float = 1800.0) -> Tuple[List[Optional[float]], List[float]]:
    """(מרכז x לכל דגימה או None, זמני מעברי סצנה) בשניות מתחילת הקטע. ([], []) על כל כשל."""
    if width <= 0 or height <= 0 or duration <= 0:
        return [], []
    w, h = _frame_size(mode, width, height)
    channels, pixel = (3, "bgr24") if mode == "face" else (1, "gray")
    graph = (f"[0:v:0]scale={w}:{h}:flags=fast_bilinear,split[a][b];[a]fps={SAMPLE_FPS:g},format={pixel}[out];"
             f"[b]select='gt(scene\\,{SCENE_THRESHOLD})',showinfo[cuts]")
    cmd = [ffmpeg_exe, "-hide_banner", "-nostats", "-hwaccel", "auto", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", path,
           "-filter_complex", graph, "-map", "[out]", "-f", "rawvideo", "pipe:1", "-map", "[cuts]", "-f", "null", "-"]
    detector = None
    try:
        import numpy as np
        if mode == "face":
            import cv2
            from utils.media.face_track import FACE_MODEL_PATH
            detector = cv2.FaceDetectorYN.create(FACE_MODEL_PATH, "", (w, h))
        centers: List[Optional[float]] = []
        previous = None
        size = w * h * channels
        with tempfile.TemporaryFile() as errors:       # stderr לקובץ: showinfo ארוך היה ממלא את הצינור ותוקע את שניהם
            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errors, creationflags=NO_WINDOW_FLAGS)
            from threading import Timer
            watchdog = Timer(timeout, process.kill)
            watchdog.start()
            try:
                assert process.stdout is not None
                while True:
                    raw = process.stdout.read(size)
                    if len(raw) < size:
                        break
                    frame = np.frombuffer(raw, dtype=np.uint8).reshape((h, w, 3) if channels == 3 else (h, w))
                    if detector is not None:
                        centers.append(_face_center(detector, frame, w))
                    else:
                        centers.append(None if previous is None else _motion_center(previous, frame))
                        previous = frame
                code = process.wait()
            finally:
                watchdog.cancel()
                if process.poll() is None:
                    process.kill()
            errors.seek(0)
            log = errors.read().decode("utf-8", errors="replace")
        if code != 0 or not centers:
            return [], []
        return centers, [float(t) for t in re.findall(r"pts_time:\s*([0-9.]+)", log)]
    except Exception:   # noqa: BLE001 - ניתוח שנכשל לא עוצר רינדור
        return [], []


def _face_center(detector: Any, frame: Any, width: int) -> Optional[float]:
    from utils.media.face_track import MIN_CONFIDENCE
    _, faces = detector.detect(frame)
    good = [f for f in (faces if faces is not None else []) if float(f[-1]) >= MIN_CONFIDENCE]
    if not good:
        return None
    best = max(good, key=lambda f: float(f[2] * f[3]))
    return float(best[0] + best[2] / 2) / width


def _smooth(values: Sequence[float]) -> List[float]:
    half = SMOOTH_SAMPLES // 2
    return [median(values[max(0, i - half):i + half + 1]) for i in range(len(values))]


def _scene_keys(times: Sequence[float], centers: Sequence[Optional[float]], begin: float, end: float, deadband: float) -> List[Key]:
    """מסלול של סצנה אחת, מ-begin עד end."""
    found = [c for c in centers if c is not None]
    if not found:
        return [(begin, 0.5)]
    filled, last = [], found[0]
    for center in centers:
        last = center if center is not None else last
        filled.append(last)
    xs = _smooth(filled)
    held = median(xs[:int(SAMPLE_FPS)])
    keys: List[Key] = [(begin, held)]
    busy_until = begin
    for i in range(len(xs) - 1):
        # שתי דגימות רצופות מחוץ לתחום, לאותו צד: קפיצה בודדת (פיצוץ, הבזק) לא מזיזה את המצלמה
        if times[i] < busy_until or abs(xs[i] - held) <= deadband or (xs[i] - held) * (xs[i + 1] - held) <= 0 or abs(xs[i + 1] - held) <= deadband:
            continue
        leave = max(keys[-1][0], times[i] - 0.25)              # יוצאים קצת לפני: הדגימה מאוחרת מהתזוזה עצמה
        j = min(len(xs) - 1, i + int(PAN_SECONDS * SAMPLE_FPS) + 1)
        while j + 1 < len(xs) and times[j] - leave < MAX_PAN_SECONDS and abs(xs[j + 1] - xs[j]) > 0.02:
            j += 1                                             # הפעולה עדיין בתנועה: פאן אחד ארוך ולא שניים עם עצירה
        arrive, target = min(end - 0.02, max(leave + PAN_SECONDS, times[j])), xs[j]
        if arrive - leave < 0.1:
            break
        if leave > keys[-1][0]:
            keys.append((leave, held))
        keys.append((arrive, target))
        held, busy_until = target, arrive
    return keys


def plan(centers: Sequence[Optional[float]], cuts: Sequence[float], duration: float) -> Optional[List[Key]]:
    """נקודות המסלול בשניות מתחילת הקטע, או None כשאין אחרי מה לעקוב."""
    if not any(c is not None for c in centers) or duration <= 0:
        return None
    step = 1.0 / SAMPLE_FPS
    bounds = [0.0]
    for cut in sorted(cuts):
        if cut - bounds[-1] >= 0.5 and duration - cut >= 0.2:      # הבזקים צמודים = אותה סצנה
            bounds.append(cut)
    deadband = DEADBAND
    while True:
        keys: List[Key] = []
        for begin, end in zip(bounds, [*bounds[1:], duration]):
            # הדגימה הראשונה אחרי המעבר משווה לפריים מהסצנה הקודמת - היא מודדת את המעבר, לא את הפעולה
            inside = [(i * step, c) for i, c in enumerate(centers) if begin + (step if begin else 0) <= i * step < end]
            scene = _scene_keys([t for t, _ in inside], [c for _, c in inside], begin, end, deadband)
            if keys:
                scene_start = scene[0][1]
                if abs(scene_start - keys[-1][1]) < 0.001:
                    scene = scene[1:]
                else:
                    keys.append((begin - 0.004, keys[-1][1]))      # פחות מפריים ב-240fps: קפיצה, לא מעבר
                    scene[0] = (begin - 0.003, scene_start)
            keys += scene
        if len(keys) <= MAX_KEYS:
            return [(round(max(0.0, t), 3), round(min(1.0, max(0.0, x)), 4)) for t, x in keys]
        deadband *= 1.5
        if deadband > 0.6:                                         # מאות מעברי סצנה: כל סצנה במקומה, בלי הנוספות
            return [(round(max(0.0, t), 3), round(x, 4)) for t, x in keys[:MAX_KEYS]]


def clean_path(raw: Any) -> List[Key]:
    """מסלול שהמשתמש ערך: [[שניות, x], ...] ממוין, מהודק ובלי כפילויות. [] כשאין נקודה תקינה."""
    points = {}
    for item in raw if isinstance(raw, (list, tuple)) else []:
        try:
            t, x = float(item[0]), float(item[1])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if 0 <= t < 1e6 and x == x:                                # x != x = NaN
            points[round(t, 3)] = round(min(1.0, max(0.0, x)), 4)
    return sorted(points.items())[:MAX_KEYS]


def shift(keys: Sequence[Key], start: float, duration: float) -> List[Key]:
    """מזמן המקור לזמן של קטע שמתחיל ב-start. נקודות מחוץ לקטע מוחלפות במיקום בקצה."""
    if not keys:
        return []
    inside = [(round(t - start, 3), x) for t, x in keys if start < t < start + duration]
    return [(0.0, round(position(keys, start), 4)), *inside, *([(round(duration, 3), round(position(keys, start + duration), 4))] if duration > 0 else [])]


def position(keys: Sequence[Key], t: float) -> float:
    if t <= keys[0][0]:
        return keys[0][1]
    for (ta, xa), (tb, xb) in zip(keys, keys[1:]):
        if t < tb:
            return xa + (xb - xa) * _ease((t - ta) / (tb - ta))
    return keys[-1][1]


def _ease(p: float) -> float:
    return p * p * (3 - 2 * p)


def _expression(keys: Sequence[Key]) -> str:
    """ביטוי ffmpeg של t. עץ if מאוזן ולא סכום: בכל פריים מחושבות רק כמה השוואות, גם עם מאות נקודות."""
    segments: List[Tuple[float, str]] = []                          # (עד איזה זמן, ביטוי)
    for (ta, xa), (tb, xb) in zip(keys, keys[1:]):
        if xa == xb:
            text = f"{xa:g}"
        else:
            p = f"((t-{ta:g})/{tb - ta:.4f})"
            text = f"({xa:g}+{xb - xa:.4f}*{p}*{p}*(3-2*{p}))"
        if segments and segments[-1][1] == text:
            segments[-1] = (tb, text)
        else:
            segments.append((tb, text))
    segments.append((float("inf"), f"{keys[-1][1]:g}"))

    def tree(part: List[Tuple[float, str]]) -> str:
        if len(part) == 1:
            return part[0][1]
        middle = len(part) // 2
        return f"if(lt(t\\,{part[middle - 1][0]:g})\\,{tree(part[:middle])}\\,{tree(part[middle:])})"
    return tree(segments)


def crop_filter(keys: Sequence[Key], out_width: int, out_height: int) -> str:
    """crop ליחס של הפלט, בגובה מלא, סביב המסלול. "" כשאין מסלול. במקור צר מהפלט החיתוך הוא לכל הרוחב (לא משנה כלום)."""
    if not keys:
        return ""
    ratio = f"{out_width}/{out_height}"
    return (f"crop=w='min(iw\\,2*floor(ih*{ratio}/2))':h='min(ih\\,2*floor(iw/({ratio})/2))'"
            f":x='max(0\\,min(iw-ow\\,iw*({_expression(keys)})-ow/2))':y='(ih-oh)/2'")


def _cache_file(path: str, start: float, duration: float, mode: str) -> str:
    stat = os.stat(path)
    text = f"{CACHE_VERSION}|{os.path.normcase(os.path.abspath(path))}|{stat.st_mtime_ns}|{stat.st_size}|{start:.2f}|{duration:.2f}|{mode}"
    return os.path.join(data_paths.path(data_paths.CROP_TRACKS), hashlib.sha1(text.encode("utf-8")).hexdigest()[:20] + ".json")


def track(path: str, start: float, duration: float, ffmpeg_exe: str, width: int, height: int, mode: str = "motion",
          cached_only: bool = False) -> Optional[List[Key]]:
    """המסלול של הקטע בזמן המקור (נשמר במטמון לפי קובץ, קטע ושיטה), או None."""
    try:
        cache = _cache_file(path, start, duration, mode)
    except OSError:
        return None
    try:
        with open(cache, encoding="utf-8") as f:
            saved = json.load(f)
        return clean_path(saved["keys"]) or None
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if cached_only:
        return None
    centers, cuts = sample(path, start, duration, ffmpeg_exe, width, height, mode)
    if not centers:
        return None
    keys = [(round(t + start, 3), x) for t, x in plan(centers, cuts, duration) or []]
    try:
        os.makedirs(os.path.dirname(cache), exist_ok=True)
        atomic_write_json(cache, {"keys": keys, "cuts": [round(c + start, 3) for c in cuts][:2000]})
        _forget_old(os.path.dirname(cache))
    except OSError:
        pass
    return keys or None


def _forget_old(folder: str) -> None:
    """המטמון נשאר קטן: רק המסלולים האחרונים. כל אחד מהם נוצר מחדש מהסרטון כשצריך."""
    files = sorted((os.path.join(folder, name) for name in os.listdir(folder) if name.endswith(".json")), key=os.path.getmtime)
    for old in files[:-CACHE_FILES]:
        os.remove(old)   # safe: a derived cache file this module wrote; it is rebuilt from the video
