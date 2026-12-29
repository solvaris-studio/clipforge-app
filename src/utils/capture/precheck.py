# utils/capture/precheck.py
#
# 28.12.2026 (2.5): "בדוק לפני הקלטה" - מקום פנוי, מקור התמונה, שמע, מיקרופון, מצלמה ומקודד, לפי ההגדרות השמורות. כל בדיקה
# פותחת את ההתקן באמת לרגע (פריים אחד, שנייה של שמע), כי התקן שמופיע ברשימה עדיין יכול להיות תפוס, מושתק או שחור (HDCP).
# כל תוצאה: {"id", "state": ok / warn / fail, "text", "fix"} - fix אומר למשתמש מה לעשות, וריק כשהכול תקין.
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, List, Optional, Sequence

from utils.capture import devices as dv

GB = 1024 ** 3
BLOCK_FREE_BYTES = 1 * GB            # פחות מזה - ההקלטה לא מתחילה (manager.start_record)
LOW_FREE_BYTES = 15 * GB
BYTES_PER_HOUR_1080P60 = 18 * GB     # הקלטה של 1080p60 בערך ב-40 מגהביט
TIMEOUT_SECONDS = 20
FRAME = (64, 36)
BLACK_LUMA = 20.0                    # ממוצע בהירות של פריים; 16 הוא שחור מלא
SILENT_DB = -80.0                    # מיקרופון מושתק נותן -91; חדר שקט בסביבות -60
_MAX_VOLUME = re.compile(r"max_volume:\s*(-?[\d.]+|-inf) dB")

Result = Dict[str, str]


def result(check: str, state: str, text: str, fix: str = "") -> Result:
    return {"id": check, "state": state, "text": text, "fix": fix}


def disk(folder: str, usage: Callable[[str], Any] = shutil.disk_usage) -> Result:
    try:
        free = usage(folder).free
    except OSError:
        return result("disk", "fail", "תיקיית ההקלטות לא נגישה", "ודא שהכונן מחובר, או בחר תיקייה אחרת")
    hours, text = free / BYTES_PER_HOUR_1080P60, f"מקום פנוי: {free / GB:.0f} GB"
    if free < BLOCK_FREE_BYTES:
        return result("disk", "fail", text, "פנה מקום בכונן. בפחות מ-1 GB ההקלטה לא מתחילה")
    if free < LOW_FREE_BYTES:
        return result("disk", "warn", text, f"זה מספיק לכ-{max(1, round(hours * 60))} דקות של 1080p60. פנה מקום לפני הקלטה ארוכה")
    return result("disk", "ok", text)


def _run(cmd: List[str], creationflags: int) -> Any:
    try:
        return subprocess.run(cmd, capture_output=True, timeout=TIMEOUT_SECONDS, creationflags=creationflags)
    except (OSError, subprocess.SubprocessError):
        return None


def frame_luma(ffmpeg_exe: str, source: Sequence[str], creationflags: int = 0, filters: str = "", skip: int = 0) -> Optional[float]:
    """הבהירות הממוצעת של פריים אחד מהמקור, או None כשהוא לא נפתח. skip - פריימים ראשונים לדלג עליהם (כרטיס שמתייצב)."""
    chain = f"{filters}select=gte(n\\,{skip}),scale={FRAME[0]}:{FRAME[1]},format=gray"
    done = _run([ffmpeg_exe, "-hide_banner", "-loglevel", "error", *source, "-vf", chain, "-frames:v", "1", "-f", "rawvideo", "-"], creationflags)
    if done is None or done.returncode != 0 or len(done.stdout) < FRAME[0] * FRAME[1]:
        return None
    return sum(done.stdout) / len(done.stdout)


def screen(ffmpeg_exe: str, index: int, creationflags: int = 0, luma: Callable[..., Optional[float]] = frame_luma) -> Result:
    if luma(ffmpeg_exe, ["-f", "lavfi", "-i", f"ddagrab=output_idx={index}:framerate=30"], creationflags, "hwdownload,format=bgra,") is not None:
        return result("source", "ok", f"לכידת המסך עובדת (מסך {index})")
    if index == 0 and luma(ffmpeg_exe, ["-f", "gdigrab", "-framerate", "30", "-i", "desktop"], creationflags) is not None:
        return result("source", "warn", "הלכידה המהירה לא זמינה, וההקלטה תשתמש בלכידה הרגילה", "עדכן את הדרייבר של כרטיס המסך")
    return result("source", "fail", f"מסך {index} לא נפתח להקלטה", "בחר מסך אחר בהגדרות. המסך הראשון הוא 0")


def card(ffmpeg_exe: str, settings: Dict[str, Any], names: Sequence[str], creationflags: int = 0,
         luma: Callable[..., Optional[float]] = frame_luma) -> Result:
    name = settings["device_video"]
    if not name:
        return result("source", "fail", "לא נבחר כרטיס לכידה", "בחר כרטיס בהגדרות ושמור")
    if name not in names:
        return result("source", "fail", f"הכרטיס {name} לא מחובר", "חבר אותו ולחץ על רענן התקנים")
    value = luma(ffmpeg_exe, ["-f", "dshow", "-rtbufsize", "256M", "-i", f"video={name}"], creationflags, "", 15)
    if value is None:
        return result("source", "fail", f"הכרטיס {name} לא נפתח", "סגור תוכנות אחרות שמשתמשות בו, כמו OBS או Discord")
    if value < BLACK_LUMA:
        profile = dv.console_profile(settings["console"])
        return result("source", "warn", "התמונה מהכרטיס שחורה", profile.note if profile else "ודא שהקונסולה דולקת ושה-HDCP בה כבוי")
    return result("source", "ok", f"הכרטיס {name} מעביר תמונה")


def camera(ffmpeg_exe: str, name: str, names: Sequence[str], creationflags: int = 0,
           luma: Callable[..., Optional[float]] = frame_luma) -> Result:
    if name not in names:
        return result("facecam", "fail", f"המצלמה {name} לא מחוברת", "חבר אותה, או בחר בלי מצלמה")
    if luma(ffmpeg_exe, ["-f", "dshow", "-i", f"video={name}"], creationflags) is None:
        return result("facecam", "fail", f"המצלמה {name} לא נפתחה", "סגור תוכנות אחרות שמשתמשות בה")
    return result("facecam", "ok", f"המצלמה {name} עובדת")


def peak_db(ffmpeg_exe: str, name: str, creationflags: int = 0) -> Optional[float]:
    """העוצמה הגבוהה ביותר בשנייה של שמע מהתקן, או None כשהוא לא נפתח."""
    done = _run([ffmpeg_exe, "-hide_banner", "-f", "dshow", "-i", f"audio={name}", "-t", "1", "-af", "volumedetect", "-f", "null", "-"], creationflags)
    found = _MAX_VOLUME.search(done.stderr.decode("utf-8", errors="replace")) if done is not None and done.returncode == 0 else None
    return float(found.group(1)) if found else None


def audio_device(check: str, label: str, ffmpeg_exe: str, name: str, names: Sequence[str], creationflags: int = 0,
                 peak: Callable[..., Optional[float]] = peak_db) -> Result:
    if name not in names:
        return result(check, "fail", f"{label}: {name} לא מחובר", "חבר אותו, או בחר התקן אחר")
    value = peak(ffmpeg_exe, name, creationflags)
    if value is None:
        return result(check, "fail", f"{label}: {name} לא נפתח", "אפשר גישה למיקרופון בהגדרות הפרטיות של Windows")
    if value < SILENT_DB:
        return result(check, "warn", f"{label}: לא נשמע כלום", "ודא שהוא לא מושתק ושהעוצמה שלו ב-Windows לא על אפס")
    return result(check, "ok", f"{label}: יש שמע")


def game_audio(available: bool) -> Result:
    if available:
        return result("game_audio", "ok", "שמע המחשב זמין")
    return result("game_audio", "warn", "שמע המחשב לא זמין, וההקלטה תהיה בלי שמע המשחק", "חבר רמקולים או אוזניות ובחר אותם כברירת המחדל ב-Windows")


def encoder(codec: str, video_args: Sequence[str]) -> Result:
    name = video_args[1] if len(video_args) > 1 else ""
    label = {"hevc": "HEVC", "av1": "AV1"}.get(codec, "H.264")
    if codec == "h264":
        return result("encoder", "ok", "קידוד H.264 במעבד")
    if name.startswith("lib"):
        return result("encoder", "warn", f"אין מקודד {label} בכרטיס המסך, וההקלטה תהיה ב-H.264 במעבד", "עדכן את הדרייבר של כרטיס המסך, או הורד את קצב הפריימים")
    return result("encoder", "ok", f"קידוד {label} בכרטיס המסך")


def run_all(checks: Sequence[Callable[[], Result]]) -> List[Result]:
    """כל הבדיקות יחד (כל אחת מחכה להתקן אחר), בסדר שבו נמסרו."""
    with ThreadPoolExecutor(max_workers=max(1, len(checks))) as pool:
        return [future.result() for future in [pool.submit(check) for check in checks]]
