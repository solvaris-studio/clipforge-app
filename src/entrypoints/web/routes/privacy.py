# entrypoints/web/routes/privacy.py
#
# 28.12.2026 (2.5): חלון "טשטוש פרטיות" בסטודיו - הפנים שזוהו בקליפ, חיפוש מילים על המסך (OCR), וערכות אזורים שמורות
# (למשל אחת לכל משחק). הטשטוש עצמו: utils/media/privacy_blur.py.
import json
import os
import threading

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from entrypoints import web_app as W
from entrypoints.web.routes.pro import _source
from utils.media import privacy_blur
from utils.media.ffprobe_cache import probe_video
from utils.shared import data_paths
from utils.shared.atomic_write import atomic_write_json
from utils.shared.ffmpeg_locator import get_ffmpeg_exe
from utils.video import video_editor_profiles as vep

router = APIRouter()
_analysis_lock = threading.Lock()          # ניתוח אחד בכל רגע: כל אחד מהם תופס את המעבד
_sets_lock = threading.Lock()
MAX_SETS = 60


def _sets_path():
    return os.path.join(os.path.dirname(vep.PROFILES_PATH), data_paths.PRIVACY_SETS)


def _read_sets():
    try:
        with open(_sets_path(), encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    return {str(name): privacy_blur.clean_regions(regions) for name, regions in data.items()} if isinstance(data, dict) else {}


def _analyze(folder, file, work):
    path = _source(folder, file)
    if not path:
        return JSONResponse({"error": "קובץ לא נמצא."}, status_code=404)
    info = probe_video(path) or {}
    if not info.get("duration") or not info.get("width"):
        return JSONResponse({"error": "לא הצלחתי לקרוא את הסרטון."}, status_code=422)
    try:
        with _analysis_lock:
            return work(path, info)
    except privacy_blur.PrivacyError as e:
        return JSONResponse({"error": str(e)}, status_code=422)


@router.get("/api/video_editor/privacy_faces")
def api_privacy_faces(folder: str = "", file: str = ""):
    """הפנים שזוהו לאורך הקליפ: לכל אחת [[שנייה, x, y, w, h], ...] - המלבן שיוסתר, כמו שהרינדור מגדיל אותו."""
    def work(path, info):
        width, height, _seconds = privacy_blur.shown_size(path, info["width"], info["height"])
        tracks = privacy_blur.face_tracks(path, 0.0, float(info["duration"]), get_ffmpeg_exe(), width, height)
        return {"faces": [[[t, *(round(v, 4) for v in privacy_blur.face_box(track, t) or box)] for t, box in track] for track in tracks],
                "hold": privacy_blur.HOLD_SECONDS}
    return _analyze(folder, file, work)


@router.post("/api/video_editor/privacy_words")
async def api_privacy_words(request: Request):
    if not W._is_same_origin(request):
        return JSONResponse({"error": "הבקשה נדחתה (Origin לא תואם)."}, status_code=403)
    body = await W.read_json(request)
    from utils.media.tesseract_locator import get_tesseract_exe, is_tesseract_available
    if not is_tesseract_available():
        return JSONResponse({"error": "לחיפוש טקסט צריך להתקין את Tesseract. אפשר גם לסמן את האזור ידנית."}, status_code=409)
    words = [str(word)[:60] for word in body.get("words") or [] if str(word).strip()][:20]

    def work(path, info):
        return {"regions": privacy_blur.find_words(path, words, float(info["duration"]), get_ffmpeg_exe(), get_tesseract_exe())}
    return await run_in_threadpool(_analyze, body.get("folder"), body.get("file"), work)


@router.get("/api/video_editor/privacy_sets")
def api_privacy_sets():
    try:
        return {"sets": _read_sets()}
    except (OSError, ValueError):
        return JSONResponse({"error": "קובץ הערכות השמורות לא נקרא."}, status_code=500)


@router.post("/api/video_editor/privacy_sets")
async def api_save_privacy_set(request: Request):
    """{name, regions} שומר ערכה; בלי אזורים - מוחק אותה."""
    if not W._is_same_origin(request):
        return JSONResponse({"error": "הבקשה נדחתה (Origin לא תואם)."}, status_code=403)
    body = await W.read_json(request)
    name = " ".join(str(body.get("name") or "").split())[:60]
    if not name:
        return JSONResponse({"error": "חסר שם לערכה."}, status_code=400)
    regions = [{key: region[key] for key in ("x", "y", "w", "h")} for region in privacy_blur.clean_regions(body.get("regions"))]
    with _sets_lock:
        try:
            sets = _read_sets()
        except (OSError, ValueError):                              # לא כותבים מעל קובץ שלא נקרא
            return JSONResponse({"error": "קובץ הערכות השמורות לא נקרא."}, status_code=500)
        sets.pop(name, None)
        if regions:
            if len(sets) >= MAX_SETS:
                return JSONResponse({"error": "יש כבר 60 ערכות. מחק אחת כדי לשמור חדשה."}, status_code=400)
            sets[name] = regions
        atomic_write_json(_sets_path(), sets, ensure_ascii=False, indent=1)
    return {"sets": sets}
