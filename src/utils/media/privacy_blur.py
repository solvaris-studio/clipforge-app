# utils/media/privacy_blur.py
#
# 28.12.2026 (2.5): טשטוש פרטיות - פנים (YuNet, אותו מודל של face_track) ואזורים שהמשתמש סימן (צ'אט, שמות, מפה).
# הכל הופך למסכה אחת: סרטון אפור קטן בזמן הקטע, לבן = מוסתר. ffmpeg מטשטש את הפריים פעם אחת ומניח את הגרסה המטושטשת רק
# במקום שהמסכה לבנה, ולכן המחיר לא תלוי במספר הפנים או האזורים ואין ביטויים שמתארכים עם הסרטון.
# הכלל: אם משהו נכשל נזרקת PrivacyError והקליפ לא מיוצא. סרטון בלי הטשטוש שביקשו גרוע מסרטון שלא נוצר.
# הזיהוי יכול לפספס פנים (פרופיל, מסכה, פנים קטנות). לכן הוא נוטה להסתיר יותר מדי, והסטודיו מבקש לבדוק לפני הייצוא.
import json
import os
import subprocess
import tempfile
from threading import Timer
from typing import Any, Dict, List, Optional, Sequence, Tuple

from utils.media.follow_crop import _cache_file, _forget_old
from utils.shared.atomic_write import atomic_write_json
from utils.shared.subprocess_flags import NO_WINDOW_FLAGS

Box = Tuple[float, float, float, float]             # x, y, רוחב, גובה - חלק מהתמונה (0-1), מהפינה השמאלית-עליונה
Track = List[Tuple[float, Box]]                     # פנים אחדות לאורך זמן

STYLES = ("blur", "solid")
FACE_FPS = 8.0
FACE_WIDTH = 960
FACE_CONFIDENCE = 0.55                              # נמוך מ-face_track: כאן פספוס גרוע מזיהוי שווא
FACE_GROW = 1.5
HOLD_SECONDS = 0.5                                  # הפנים נשארות מוסתרות קצת לפני הזיהוי הראשון ואחרי האחרון
GAP_SECONDS = 1.0                                   # פספוס קצר באמצע: ממשיכים בין שני הזיהויים
MASK_FPS = 15
MASK_WIDTH = 320
MAX_REGIONS = 40
CACHE_MODE = "blur_faces_1"


class PrivacyError(RuntimeError):
    """הטשטוש לא יכול לצאת כמו שביקשו - אסור לייצא את הקליפ."""


def clean_regions(raw: Any) -> List[Dict[str, float]]:
    """אזורים מהממשק: {x, y, w, h} כחלק מהתמונה, ואפשר start/end בשניות בזמן המקור. אזור לא תקין מושמט."""
    out: List[Dict[str, float]] = []
    for item in raw if isinstance(raw, (list, tuple)) else []:
        try:
            x, y, w, h = (float(item[key]) for key in ("x", "y", "w", "h"))
            start = float(item.get("start") or 0.0)
            end = float(item["end"]) if item.get("end") not in (None, "") else None
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
        if any(v != v or abs(v) == float("inf") for v in (x, y, w, h, start, end or 0.0)):
            continue
        left, top, right, bottom = max(0.0, x), max(0.0, y), min(1.0, x + w), min(1.0, y + h)
        if right - left < 0.002 or bottom - top < 0.002 or (end is not None and end <= max(0.0, start)):
            continue
        region = {"x": round(left, 4), "y": round(top, 4), "w": round(right - left, 4), "h": round(bottom - top, 4)}
        if start > 0:
            region["start"] = round(start, 3)
        if end is not None:
            region["end"] = round(end, 3)
        out.append(region)
    return out[:MAX_REGIONS]


def parse_regions(text: str) -> List[Dict[str, float]]:
    """--blur-regions: JSON. טקסט שלא נקרא, או אזור שלא נקרא, הוא שגיאה ולא "אין אזורים"."""
    if not str(text or "").strip():
        return []
    try:
        raw = json.loads(text)
    except ValueError as e:
        raise PrivacyError("אזורי הטשטוש לא נקראו") from e
    regions = clean_regions(raw)
    if not isinstance(raw, list) or len(regions) != len(raw):
        raise PrivacyError("אחד מאזורי הטשטוש לא תקין")
    return regions


# --- פנים ---

def _detect(path: str, start: float, duration: float, ffmpeg_exe: str, width: int, height: int, timeout: float) -> List[List[Box]]:
    import cv2
    import numpy as np
    from utils.media.face_track import FACE_MODEL_PATH
    w = min(FACE_WIDTH, max(2, width // 2 * 2))
    h = max(2, int(round(w * height / width / 2)) * 2)
    cmd = [ffmpeg_exe, "-v", "error", "-hwaccel", "auto", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}", "-i", path, "-map", "0:v:0",
           "-vf", f"fps={FACE_FPS:g},scale={w}:{h}:flags=fast_bilinear,format=bgr24", "-f", "rawvideo", "pipe:1"]
    detector = cv2.FaceDetectorYN.create(FACE_MODEL_PATH, "", (w, h), FACE_CONFIDENCE)
    found: List[List[Box]] = []
    size = w * h * 3
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errors, creationflags=NO_WINDOW_FLAGS)
        watchdog = Timer(timeout, process.kill)
        watchdog.start()
        try:
            assert process.stdout is not None
            while True:
                raw = process.stdout.read(size)
                if len(raw) < size:
                    break
                _, faces = detector.detect(np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 3))
                found.append([(float(f[0]) / w, float(f[1]) / h, float(f[2]) / w, float(f[3]) / h) for f in (faces if faces is not None else [])])
            code = process.wait()
        finally:
            watchdog.cancel()
            if process.poll() is None:
                process.kill()
        if code != 0 or not found:
            errors.seek(0)
            raise PrivacyError("זיהוי הפנים נכשל: " + errors.read().decode("utf-8", errors="replace").strip()[-200:])
    return found


def link(frames: Sequence[Sequence[Box]]) -> List[Track]:
    """מחבר זיהויים של אותן פנים בין דגימות, לפי מרחק ביחס לגודל. פספוס עד GAP_SECONDS לא חותך את המסלול."""
    tracks: List[Track] = []
    for index, boxes in enumerate(frames):
        t = index / FACE_FPS
        open_tracks = [track for track in tracks if 0 < t - track[-1][0] <= GAP_SECONDS + 1e-6]
        for box in sorted(boxes, key=lambda b: -b[2] * b[3]):
            cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
            best, best_distance = None, 1.0
            for track in open_tracks:
                last = track[-1][1]
                reach_x, reach_y = 1.2 * max(last[2], box[2]), 1.2 * max(last[3], box[3])
                distance = max(abs(last[0] + last[2] / 2 - cx) / reach_x, abs(last[1] + last[3] / 2 - cy) / reach_y)
                if distance < best_distance:
                    best, best_distance = track, distance
            if best is None:
                tracks.append([(t, box)])
            else:
                best.append((t, box))
                open_tracks = [track for track in open_tracks if track is not best]
    return tracks


def face_tracks(path: str, start: float, duration: float, ffmpeg_exe: str, width: int, height: int, timeout: float = 3600.0) -> List[Track]:
    """הפנים בקטע, בזמן המקור (מהמטמון כשאפשר). כשל = PrivacyError; רשימה ריקה = באמת לא נמצאו פנים."""
    if width <= 0 or height <= 0 or duration <= 0:
        raise PrivacyError("מידות הסרטון לא ידועות - אי אפשר לזהות פנים")
    cache = None
    try:
        cache = _cache_file(path, start, duration, CACHE_MODE)
        with open(cache, encoding="utf-8") as f:
            return [[(float(t), (float(b[0]), float(b[1]), float(b[2]), float(b[3]))) for t, b in track] for track in json.load(f)["faces"]]
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        pass
    try:
        frames = _detect(path, start, duration, ffmpeg_exe, width, height, timeout)
    except PrivacyError:
        raise
    except Exception as e:   # noqa: BLE001 - גם מודל חסר או OpenCV שבור עוצרים את הקליפ
        raise PrivacyError(f"זיהוי הפנים נכשל: {e}") from e
    tracks = [[(round(t + start, 3), (round(b[0], 4), round(b[1], 4), round(b[2], 4), round(b[3], 4))) for t, b in track] for track in link(frames)]
    if cache:
        try:
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            atomic_write_json(cache, {"faces": tracks})
            _forget_old(os.path.dirname(cache))
        except OSError:
            pass
    return tracks


def face_box(track: Track, t: float) -> Optional[Box]:
    """המקום של הפנים בזמן t, מוגדל ל-FACE_GROW, או None כשהן לא בתמונה. בין שתי דגימות: המלבן שמכיל את שתיהן."""
    if not track[0][0] - HOLD_SECONDS <= t <= track[-1][0] + HOLD_SECONDS:
        return None
    before = next((box for time, box in reversed(track) if time <= t), track[0][1])
    after = next((box for time, box in track if time >= t), track[-1][1])
    left, top = min(before[0], after[0]), min(before[1], after[1])
    right, bottom = max(before[0] + before[2], after[0] + after[2]), max(before[1] + before[3], after[1] + after[3])
    grow_x, grow_y = (right - left) * (FACE_GROW - 1) / 2, (bottom - top) * (FACE_GROW - 1) / 2
    return left - grow_x, top - grow_y, right - left + 2 * grow_x, bottom - top + 2 * grow_y


# --- המסכה ---

def mask_frame(size: Tuple[int, int], t: float, regions: Sequence[Dict[str, float]], tracks: Sequence[Track]) -> Any:
    """פריים אחד של המסכה בזמן המקור t."""
    import math

    import cv2
    import numpy as np
    w, h = size
    frame = np.zeros((h, w), dtype=np.uint8)
    slack = 1.0 / MASK_FPS                                    # האזור מתחיל פריים-מסכה אחד לפני, כדי שלא יציץ בתחילתו
    for region in regions:
        if region.get("start", 0.0) - slack <= t <= region.get("end", float("inf")):
            left, top = math.floor(region["x"] * w), math.floor(region["y"] * h)
            frame[top:math.ceil((region["y"] + region["h"]) * h), left:math.ceil((region["x"] + region["w"]) * w)] = 255
    for track in tracks:
        box = face_box(track, t)
        if box:
            center = (int(round((box[0] + box[2] / 2) * w)), int(round((box[1] + box[3] / 2) * h)))
            cv2.ellipse(frame, center, (math.ceil(box[2] * w / 2) + 1, math.ceil(box[3] * h / 2) + 1), 0, 0, 360, 255, -1)
    return frame


def write_mask(target: str, start: float, duration: float, width: int, height: int, regions: Sequence[Dict[str, float]],
               tracks: Sequence[Track], ffmpeg_exe: str) -> None:
    """כותב את המסכה של הקטע שמתחיל ב-start (זמן המקור). הזמן בקובץ מתחיל מ-0, כמו הזמן בגרף."""
    size = (MASK_WIDTH, max(2, int(round(MASK_WIDTH * height / width / 2)) * 2))
    cmd = [ffmpeg_exe, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{size[0]}x{size[1]}", "-r", str(MASK_FPS), "-i", "pipe:0",
           "-c:v", "ffv1", "-pix_fmt", "gray", target]
    process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW_FLAGS)
    try:
        assert process.stdin is not None
        for index in range(max(1, int(duration * MASK_FPS))):
            process.stdin.write(mask_frame(size, start + index / MASK_FPS, regions, tracks).tobytes())
        process.stdin.close()
        if process.wait(timeout=60) != 0 or not os.path.getsize(target):
            raise PrivacyError("יצירת מסכת הטשטוש נכשלה")
    except (OSError, subprocess.TimeoutExpired) as e:
        raise PrivacyError("יצירת מסכת הטשטוש נכשלה") from e
    finally:
        if process.poll() is None:
            process.kill()


def filter_chain(mask_path: str, width: int, height: int, style: str = "blur", high_bit_depth: bool = False) -> str:
    """קטע גרף שנכנס בתוך שרשרת הווידאו (מתחיל ומסתיים בלי תוויות), על הפריים של המקור לפני כל שינוי גודל, סיבוב או זמן.
    המסכה נגמרת קצת לפני הווידאו (write_mask) והפריים האחרון שלה נשאר עד הסוף: מסכה ארוכה מהווידאו הייתה מאריכה את הפלט.
    """
    from utils.video.video_editor_filters_basic import _escape_ffmpeg_filter_path
    if style == "solid":
        hide = "drawbox=t=fill:color=black"
    else:
        # הקטנה עד שפנים או מילה הן נקודות בודדות, והגדלה חזרה: מידע שנמחק לא חוזר, בשונה מטשטוש עדין
        small = max(12, min(40, width // 48))
        hide = f"scale={small}:{max(8, round(small * height / width))}:flags=area,scale={width}:{height}:flags=bicubic"
    layout = "yuv420p10" if high_bit_depth else "yuv420"
    return (f"split[__pv_main][__pv_src];[__pv_src]{hide}[__pv_hidden];"
            f"movie='{_escape_ffmpeg_filter_path(mask_path)}',scale={width}:{height}:flags=neighbor,format=gray[__pv_mask];"
            f"[__pv_hidden][__pv_mask]alphamerge[__pv_cover];[__pv_main][__pv_cover]overlay=0:0:format={layout}")


def shown_size(path: str, width: int, height: int) -> Tuple[int, int, Optional[float]]:
    """(רוחב, גובה, אורך הווידאו עצמו - השמע יכול להיות ארוך ממנו - או None). מידות הפריים כמו ש-ffmpeg מפענח אותו: צילום טלפון שמור לרוחב עם סימון סיבוב, ו-ffmpeg מסובב אותו לפני הפילטרים.
    מסכה במידות הלא נכונות הייתה מכסה רק חלק מהתמונה."""
    from utils.shared.ffmpeg_locator import get_ffprobe_exe
    try:
        result = subprocess.run([get_ffprobe_exe(), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration:stream_side_data=rotation:stream_tags=DURATION",
                                 "-of", "json", path], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                                creationflags=NO_WINDOW_FLAGS)
        streams = json.loads(result.stdout or "")["streams"]
        turns = [int(round(float(item["rotation"]))) for stream in streams for item in stream.get("side_data_list") or [] if "rotation" in item]
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as e:
        raise PrivacyError("מידות הסרטון לא ידועות") from e
    seconds = None
    for stream in streams:
        try:
            tag = str((stream.get("tags") or {}).get("DURATION") or "")          # MKV: "00:00:04.000000000"
            seconds = float(stream["duration"]) if stream.get("duration") else sum(float(p) * 60 ** i for i, p in enumerate(reversed(tag.split(":")))) or None
        except (TypeError, ValueError):
            pass
    return (*((height, width) if turns and turns[0] % 180 else (width, height)), seconds)


def prepare(path: str, start: float, duration: float, width: int, height: int, ffmpeg_exe: str, folder: str, *, faces: bool,
            regions: Sequence[Dict[str, float]], style: str = "blur", high_bit_depth: bool = False,
            face_window: Optional[Tuple[float, float]] = None) -> Tuple[str, int]:
    """(הקטע לגרף, כמה פנים). face_window - (התחלה, אורך) בזמן המקור: תצוגה מקדימה מזהה פנים רק סביב הפריים שלה.
    ("", 0) כשאין מה להסתיר."""
    if not width or not height:
        raise PrivacyError("מידות הסרטון לא ידועות")
    if not faces and not regions:
        return "", 0
    width, height, video_seconds = shown_size(path, width, height)
    tracks = face_tracks(path, *(face_window or (start, duration)), ffmpeg_exe, width, height) if faces else []
    if not tracks and not regions:
        return "", 0
    mask = os.path.join(folder, "privacy_mask.mkv")
    write_mask(mask, start, min(duration, max(0.1, video_seconds - start)) if video_seconds else duration, width, height, regions, tracks, ffmpeg_exe)
    return filter_chain(mask, width, height, style, high_bit_depth), len(tracks)


# --- טקסט ---

def _data_boxes(data: Dict[str, List[Any]], words: Sequence[str], size: Tuple[int, int]) -> List[Box]:
    boxes: List[Box] = []
    for i, text in enumerate(data.get("text") or []):
        value = str(text).strip().lower()
        if value and any(word in value for word in words):
            x, y, w, h = (int(data[key][i]) for key in ("left", "top", "width", "height"))
            pad = 0.35 * h
            boxes.append(((x - pad) / size[0], (y - pad) / size[1], (w + 2 * pad) / size[0], (h + 2 * pad) / size[1]))
    return boxes


def merge_seen(seen: Sequence[Tuple[float, Sequence[Box]]], step: float) -> List[Dict[str, float]]:
    """אותה מילה באותו מקום בדגימות רצופות = אזור אחד, מדגימה לפני עד דגימה אחרי."""
    regions: List[Dict[str, float]] = []
    for t, boxes in seen:
        for box in boxes:
            cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
            same = next((r for r in regions if r["end"] >= t - step - 1e-6
                         and abs(r["x"] + r["w"] / 2 - cx) < 0.5 * max(r["w"], box[2]) and abs(r["y"] + r["h"] / 2 - cy) < 0.5 * max(r["h"], box[3])), None)
            if same is None:
                regions.append({"x": box[0], "y": box[1], "w": box[2], "h": box[3], "start": max(0.0, t - step), "end": t + step})
                continue
            left, top = min(same["x"], box[0]), min(same["y"], box[1])
            right, bottom = max(same["x"] + same["w"], box[0] + box[2]), max(same["y"] + same["h"], box[1] + box[3])
            same.update(x=left, y=top, w=right - left, h=bottom - top, end=t + step)
    return clean_regions(regions)


def find_words(path: str, words: Sequence[str], duration: float, ffmpeg_exe: str, tesseract_exe: str, max_samples: int = 240) -> List[Dict[str, float]]:
    """אזורים שבהם מופיעות המילים (שם משתמש, שם אמיתי), לפי OCR של פריים כל שנייה או יותר. הצעה בלבד - המשתמש בודק."""
    from concurrent.futures import ThreadPoolExecutor

    import pytesseract
    from PIL import Image

    from utils.media.ocr_highlights import _resolve_ocr_lang
    wanted = [w for w in (str(word).strip().lower() for word in words) if len(w) >= 2][:20]
    if not wanted or duration <= 0:
        return []
    pytesseract.pytesseract.tesseract_cmd = tesseract_exe
    lang = _resolve_ocr_lang()
    step = max(1.0, duration / max_samples)
    with tempfile.TemporaryDirectory(prefix="cf_words_") as folder:
        result = subprocess.run([ffmpeg_exe, "-v", "error", "-hwaccel", "auto", "-i", path, "-map", "0:v:0", "-vf",
                                 f"fps=1/{step:g}:round=down,scale='min(1920,iw)':-2", os.path.join(folder, "%05d.png")],
                                capture_output=True, timeout=900, creationflags=NO_WINDOW_FLAGS)
        names = sorted(os.listdir(folder))
        if result.returncode != 0 or not names:
            raise PrivacyError("קריאת הפריימים נכשלה")

        def read(name: str) -> List[Box]:
            with Image.open(os.path.join(folder, name)) as image:
                data = pytesseract.image_to_data(image, lang=lang, config="--psm 11", output_type=pytesseract.Output.DICT)
                return _data_boxes(data, wanted, image.size)
        with ThreadPoolExecutor(max_workers=4) as pool:
            boxes = list(pool.map(read, names))
    return merge_seen([(i * step, found) for i, found in enumerate(boxes)], step)
