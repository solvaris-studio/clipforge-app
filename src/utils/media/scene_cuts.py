# utils/media/scene_cuts.py
#
# זמני חילופי-סצנה בסרטון (פילטר scene של FFmpeg). 28.12.2026 (2.5): עבר לכאן מ-routes/pro.py - גם הפרקים האוטומטיים משתמשים בו.
import re

# קובץ ארוך מזה: זיהוי הסצנות מפענח רק פריימי מפתח (דיוק של שניות בודדות). פענוח מלא של הקלטת משחק של שעה ב-4K
# תפס את המעבד יותר מ-15 דק' - גם באמצע רינדור - ונפל על ה-timeout בלי מטמון, אז חזר בכל פתיחה (הרצה מקצה לקצה, 16.10)
FULL_DECODE_MAX_SECONDS = 600
MAX_CUTS = 2000


def detect(path, run_ffmpeg, threshold=0.3):
    """run_ffmpeg(args, timeout) מריץ את ffmpeg ומחזיר CompletedProcess (השרת מריץ דרך התור שלו)."""
    from utils.media.ffprobe_cache import probe_video
    duration = (probe_video(path) or {}).get("duration") or 0
    keyframes_only = ["-skip_frame", "nokey"] if duration > FULL_DECODE_MAX_SECONDS else []
    result = run_ffmpeg([*keyframes_only, "-i", path, "-an", "-vf", f"scale=160:-2,select='gt(scene,{threshold})',showinfo", "-f", "null", "-"], timeout=900)
    return [round(float(m), 2) for m in re.findall(r"pts_time:([0-9.]+)", result.stderr or "")][:MAX_CUTS]
