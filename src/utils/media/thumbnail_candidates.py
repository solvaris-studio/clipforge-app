# utils/media/thumbnail_candidates.py
#
# מחלץ כמה תמונות ממוזערות "מועמדות" מקליפ (item: A/B thumbnail testing) -
# פריימים ב-20%/50%/80% מהאורך (אותו רעיון בדיוק כמו utils/media/clip_tagger.py's
# חילוץ 3 פריימים לתיוג AI, אבל כאן ברזולוציה המקורית - לא מוקטן - כי אלה
# מיועדות לשמש בפועל כתמונה ממוזערת אמיתית ב-YouTube, לא רק לניתוח AI פנימי).
#
# "A/B testing" כאן הוא במובן *רציף* (מחליפים תמונה ממוזערת, משווים ביצועים
# לפני/אחרי) - YouTube Data API הציבורי לא חושף בכלל את תכונת ה-"Test & Compare"
# הפנימית של YouTube Studio (פיצול תנועה בו-זמנית בין כמה תמונות) - אין דרך
# API לעשות את זה, אז לא מתיימרים לבנות את זה.

import os
import subprocess

from utils.media.thumbnail_generator import extract_frame_at_timestamp, get_video_duration_via_ffprobe
from utils.shared.subprocess_flags import NO_WINDOW_FLAGS

CANDIDATE_TIMESTAMP_FRACTIONS = (0.2, 0.5, 0.8)


def generate_candidates(video_path, out_dir, ffmpeg_exe, ffprobe_exe):
    """שולף עד len(CANDIDATE_TIMESTAMP_FRACTIONS) תמונות מועמדות ל-out_dir
    (candidate_0.jpg, candidate_1.jpg, ...). מחזיר רק את הנתיבים שחילוץ הפריים
    הצליח בהם בפועל - קליפ קצר במיוחד/פגום עשוי להניב פחות מהמלא."""
    duration = get_video_duration_via_ffprobe(video_path, ffprobe_exe)
    os.makedirs(out_dir, exist_ok=True)
    candidate_paths = []
    for i, fraction in enumerate(CANDIDATE_TIMESTAMP_FRACTIONS):
        out_path = os.path.join(out_dir, f"candidate_{i}.jpg")
        if extract_frame_at_timestamp(video_path, max(0.1, duration * fraction), out_path, ffmpeg_exe):
            candidate_paths.append(out_path)
    return candidate_paths


MOTION_SIZE = (480, 270)      # ריבוע הכרטיס בגלריה הוא 16:9; קליפ לאורך מקבל שוליים שחורים, כמו שהוא נראה בנגן
MOTION_FRAMES_PER_SECOND = 2


def make_motion_preview(video_path, duration, out_path, ffmpeg_exe):
    """WebP מונפש (בלולאה) מהפריימים של CANDIDATE_TIMESTAMP_FRACTIONS - לריחוף על כרטיס בגלריה. נכתב לקובץ זמני ומוחלף
    בסוף, כדי שקובץ חלקי לא יישאר במטמון. False - לא נוצר."""
    width, height = MOTION_SIZE
    inputs, chains, labels = [], [], ""
    for i, fraction in enumerate(CANDIDATE_TIMESTAMP_FRACTIONS):
        inputs += ["-ss", f"{max(0.0, duration * fraction):.3f}", "-t", "1", "-i", video_path]
        chains.append(f"[{i}:v:0]trim=end_frame=1,scale={width}:{height}:force_original_aspect_ratio=decrease,"
                      f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p,setpts={i}/TB[f{i}]")
        labels += f"[f{i}]"
    count, partial = len(CANDIDATE_TIMESTAMP_FRACTIONS), out_path + ".partial.webp"
    cmd = [ffmpeg_exe, "-y", "-v", "error", *inputs, "-filter_complex", ";".join(chains) + f";{labels}interleave=n={count},setpts=N/{MOTION_FRAMES_PER_SECOND}/TB[out]",
           "-map", "[out]", "-r", str(MOTION_FRAMES_PER_SECOND), "-c:v", "libwebp_anim", "-quality", "70", "-loop", "0", partial]
    try:
        done = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, creationflags=NO_WINDOW_FLAGS)
        if done.returncode == 0 and os.path.getsize(partial) > 0:
            os.replace(partial, out_path)
            return True
    except (OSError, subprocess.SubprocessError):
        pass
    if os.path.exists(partial):
        os.remove(partial)
    return False
