# entrypoints/web/routes/moments.py
#
# 28.12.2026 (2.5): מה שהסטודיו מציע לפי העוצמה והסצנות של הקלטה - הרגעים ל"הקלטה ארוכה לכמה שורטס" (לבחירה לפני הרינדור)
# ופרקים לסרטון. החישוב: utils/media/moment_finder.py ו-utils/media/auto_chapters.py.
import hashlib
import math
import os
import subprocess

from fastapi import APIRouter
from fastapi.responses import FileResponse, JSONResponse

from entrypoints import web_app as W
from entrypoints.web.routes import pro
from utils.capture import marks
from utils.media import audio_tracks, auto_chapters, moment_finder
from utils.media.ffprobe_cache import probe_video
from utils.media.timelapse import find_video_files
from utils.shared.ffmpeg_locator import get_ffmpeg_exe, get_ffprobe_exe
from utils.video import highlight_detect, media_pool

router = APIRouter()
MAX_CANDIDATES = 20
WAVE_BARS = 240
WAVE_FLOOR_DB = -60.0


def _compute_levels(path):
    samples = highlight_detect.decode_mono_samples(path, get_ffmpeg_exe())
    if samples is None:
        return {"levels": [], "average": None}
    levels, average = highlight_detect.chunk_levels_dbfs(samples, 8000)
    return {"levels": [round(value, 1) for value in levels], "average": round(average, 2)}


def _levels(path):
    return pro._cached("levels", path, _compute_levels)


def wave_bars(levels, count=WAVE_BARS):
    """The loudest level in each of up to count equal parts of the recording, for the waveform on the Shorts screen: 0 is the
    quietest part and 1 the loudest, so the peaks stand out in a loud recording too."""
    count = min(count, len(levels))
    edges = [i * len(levels) // count for i in range(count + 1)] if count else []
    loudest = [max(WAVE_FLOOR_DB, *levels[a:b]) for a, b in zip(edges, edges[1:])]
    low, high = min(loudest, default=0.0), max(loudest, default=0.0)
    return [round(((value - low) / (high - low)) ** 1.5, 2) if high > low else 0.0 for value in loudest]


@router.get("/api/long_shorts/frame")
def api_long_shorts_frame(folder: str = "", file: str = "", at: float = 0.0):
    """A vertical still of one moment, cropped to the middle like the Short itself."""
    path = pro._source(folder, file)
    if not path or not math.isfinite(at) or at < 0:
        return JSONResponse({"error": "קובץ לא נמצא."}, status_code=404)
    stat = os.stat(path)
    key = hashlib.sha1(f"{os.path.realpath(path)}|{stat.st_size}|{stat.st_mtime_ns}|{at:.2f}".encode("utf-8")).hexdigest()[:20]
    os.makedirs(W.PREVIEWS_DIR, exist_ok=True)
    thumb = os.path.join(W.PREVIEWS_DIR, f"moment_{key}.jpg")
    with media_pool.single_flight(thumb):
        if not os.path.exists(thumb):
            cmd = [get_ffmpeg_exe(), "-v", "error", "-ss", f"{at:.2f}", "-i", path, "-frames:v", "1", "-vf", "crop='min(iw,ih*9/16)':ih,scale=270:-2", thumb]
            try:
                media_pool.run(cmd, capture_output=True, timeout=30, creationflags=W.NO_WINDOW_FLAGS)
            except (OSError, subprocess.TimeoutExpired):
                pass
    if not os.path.exists(thumb):
        return JSONResponse({"error": "יצירת תמונה ממוזערת נכשלה."}, status_code=500)
    return FileResponse(thumb, media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})


@router.get("/api/long_shorts/files")
def api_long_shorts_files(folder: str = ""):
    if not folder or not os.path.isdir(folder) or W._is_under_data_dir(folder):
        return JSONResponse({"error": "בחר תיקייה עם הקלטות."}, status_code=400)
    return {"files": [os.path.basename(path) for path in find_video_files(folder)]}


@router.get("/api/long_shorts/moments")
def api_long_shorts_moments(folder: str = "", file: str = "", length: float = 30.0, threshold: float = 18.0):
    path = pro._source(folder, file)
    if not path:
        return JSONResponse({"error": "קובץ לא נמצא."}, status_code=404)
    try:
        data = _levels(path)
    except (OSError, ValueError) as e:
        return JSONResponse({"error": str(e) if isinstance(e, ValueError) else "ffmpeg לא נמצא."}, status_code=503)
    info = probe_video(path) or {}
    duration = float(info.get("duration") or 0)
    length = max(5.0, min(180.0, length))
    marked = moment_finder.marked_moments(marks.read(path), data["levels"], data["average"] or 0.0, duration, length)
    found = moment_finder.find_moments(data["levels"], data["average"], duration, count=MAX_CANDIDATES, length=length,
                                       threshold_offset_db=max(3.0, min(40.0, threshold))) if data["levels"] else []
    return {"duration": duration, "moments": [list(moment) for moment in moment_finder.with_marked(marked, found, MAX_CANDIDATES)],
            "marked": [moment.start for moment in marked], "levels": wave_bars(data["levels"]), "height": info.get("height"),
            "mic": audio_tracks.find_mic_track(audio_tracks.audio_titles(path, get_ffprobe_exe())) is not None, **({} if data["levels"] else {"no_audio": True})}


@router.post("/api/video_editor/suggest_chapters")
def api_video_editor_suggest_chapters(payload: dict):
    path = pro._source(payload.get("folder"), payload.get("file"))
    if not path:
        return JSONResponse({"error": "קובץ לא נמצא."}, status_code=404)
    removed = []
    for item in payload.get("remove_ranges") if isinstance(payload.get("remove_ranges"), list) else []:
        if isinstance(item, list) and len(item) == 2:
            start, end = (W._clamped_float(value, 0.0, 1e6) for value in item)
            if start is not None and end is not None and end > start:
                removed.append((start, end))
    try:
        data = _levels(path)
        cuts = pro._cached("scenes", path, pro.compute_scene_cuts)["cuts"]
    except subprocess.TimeoutExpired:
        return JSONResponse({"error": "זיהוי הסצנות לקח יותר מדי זמן."}, status_code=504)
    except (OSError, ValueError) as e:
        return JSONResponse({"error": str(e) if isinstance(e, ValueError) else "ffmpeg לא נמצא."}, status_code=503)
    levels = data["levels"]
    if not levels:   # בלי שמע - רק לפי הסצנות, על ציר זמן "שטוח"
        levels = [0.0] * int(float((probe_video(path) or {}).get("duration") or 0) * 1000 / highlight_detect.CHUNK_MS)
    kept = (W._clamped_float(payload.get("trim_start"), 0.0, 1e6) or 0.0, W._clamped_float(payload.get("trim_duration"), 0.0, 1e6) or 0.0, removed)
    _, marked = auto_chapters.kept_timeline(levels, marks.read(path), *kept)
    levels, cuts = auto_chapters.kept_timeline(levels, cuts, *kept)
    return {"chapters": auto_chapters.suggest(levels, cuts, W._clamped_float(payload.get("speed"), 0.1, 20.0) or 1.0, marked)}
