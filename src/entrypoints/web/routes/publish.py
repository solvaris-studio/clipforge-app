# entrypoints/web/routes/publish.py
#
# 28.12.2026 (2.5): טופס הפרסום במסך "תוצרים" - הצעת טקסט, ומצב כל פלטפורמה (מונה תווים והתאמת הקובץ) בזמן ההקלדה.
# הפרסום עצמו ב-routes הקיימים (routes/clips.py: youtube_export, publish/package, publish/discord). utils/bot/publish_form.py.
import os
import shutil
import tempfile
from contextlib import contextmanager

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from entrypoints import web_app as W
from utils.bot import platforms, publish_form, youtube_extras
from utils.media import ffprobe_cache, thumbnail_generator

router = APIRouter()
THUMBNAIL_BOX = (1280, 1280)      # יוטיוב מקבל עד 2MB; פריים מלא של 4K גדול מזה


def probe(path):
    try:
        return ffprobe_cache.probe_video(path) or {}
    except Exception:
        return {}


def form_text(payload):
    """(כותרת, תיאור, תגיות) מהטופס. הכל ריק = הטופס לא מולא, והפרסום ממשיך עם הטקסט שהאפליקציה מציעה."""
    return (str(payload.get("title") or "").strip(), str(payload.get("description") or "").strip(),
            publish_form.tag_list(payload.get("tags")))


@contextmanager
def chosen_thumbnail(path, payload):
    """הפריים שנבחר בטופס (thumbnail_at, בשניות) כקובץ JPEG זמני, או None כשלא נבחר או שהחילוץ נכשל."""
    try:
        at = float(payload.get("thumbnail_at"))
    except (TypeError, ValueError):
        at = -1.0
    if not 0 <= at < 24 * 3600:
        yield None
        return
    folder = tempfile.mkdtemp(prefix="clipforge_thumb_")
    try:
        yield _extract(path, at, os.path.join(folder, "thumbnail.jpg"))
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _extract(path, at, out):
    from PIL import Image
    from utils.video.video_editor_fps_hdr import is_hdr_source
    try:
        if not thumbnail_generator.extract_frame_at_timestamp(path, at, out, W.get_ffmpeg_exe(),
                                                              tonemap_hdr=is_hdr_source(probe(path).get("color_transfer"))):
            return None
        with Image.open(out) as image:
            small = image.convert("RGB")
        small.thumbnail(THUMBNAIL_BOX)
        small.save(out, quality=90)
        return out
    except Exception as e:
        W.worker.log_queue.put((f"⚠️ חילוץ התמונה הממוזערת נכשל: {e}\n", "red"))
        return None


@router.post("/api/publish/suggest")
async def api_publish_suggest(request: Request):
    """כותרת, תיאור ותגיות מוצעים (Gemini כשיש מפתח, אחרת תבנית). רק בלחיצה - זו קריאה לרשת."""
    if not W._is_same_origin(request):
        return JSONResponse({"error": "הבקשה נדחתה (Origin לא תואם)."}, status_code=403)
    payload = await W.read_json(request)
    validated = W._validate_publishable_path(payload.get("path", ""))
    if not validated:
        return JSONResponse({"error": "קובץ לא נמצא."}, status_code=400)
    from entrypoints.web.routes.clips import _seo_or_none
    seo = await run_in_threadpool(_seo_or_none, validated)
    if not seo:
        return JSONResponse({"error": "הצעת הטקסט נכשלה - הפרטים בלוג."}, status_code=500)
    return {"title": seo["title"], "description": seo["description"], "tags": [t.lstrip("#") for t in seo["hashtags"]],
            "source": seo["source"]}


@router.post("/api/publish/check")
async def api_publish_check(request: Request):
    """שורה לכל פלטפורמה: כמה תווים מתוך המגבלה, ואזהרות על הקובץ. סרטון אנכי עד 3 דקות מופיע כ-Shorts ולא כ-YouTube."""
    if not W._is_same_origin(request):
        return JSONResponse({"error": "הבקשה נדחתה (Origin לא תואם)."}, status_code=403)
    payload = await W.read_json(request)
    validated = W._validate_publishable_path(payload.get("path", ""))
    if not validated:
        return JSONResponse({"error": "קובץ לא נמצא."}, status_code=400)
    title, description, tags = form_text(payload)

    def rows():
        info = probe(validated)
        size = os.path.getsize(validated)
        short = youtube_extras.is_short(info.get("width") or 0, info.get("height") or 0, info.get("duration") or 0)
        result = []
        for platform in platforms.PLATFORMS.values():
            if platform.id in ("discord_50", "youtube" if short else "shorts"):
                continue
            extras = "#Shorts" if short and "#shorts" not in description.lower() else ""
            result.append({"id": platform.id, "label": platform.label, "how": platform.how,
                           "warnings": platforms.check(platform, info, size),
                           **publish_form.usage(platform, title, description, tags, extras if platform.how == "api" else "")})
        return result

    return {"platforms": await run_in_threadpool(rows)}
