# utils/media/waveform.py
#
# 29.12.2026 (2.5): שיאי עוצמה לציור גל קול, בלי לטעון את כל השמע לזיכרון. עד 2.0.1 זה עבר דרך pydub: הקלטה של שלוש שעות
# תפסה 3GB בשרת ולקחה כמעט דקה, בכל פעם שבחרו אותה בסטודיו. כאן ffmpeg מזרים, ונשאר רק השיא של כל עשירית שנייה.
import subprocess
import tempfile
import wave
from typing import Any, BinaryIO, Dict, List

import numpy as np

from utils.shared import child_guard
from utils.shared.ffmpeg_locator import get_ffmpeg_exe
from utils.shared.subprocess_flags import NO_WINDOW_FLAGS

POINTS = 700
RATE = 48000
FULL_SCALE = 32768
BUCKET_SECONDS = 0.1
_READ_BUCKETS = 100   # עשר שניות שמע בכל קריאה


class WaveformError(Exception):
    """הודעה שמוצגת למשתמש כמו שהיא."""


def _peaks_of(stream: Any, rate: int, channels: int = 1, points: int = POINTS) -> Dict[str, Any]:
    """stream.read(bytes) של דגימות int16. קובץ קצר מקבל דליים קטנים יותר, כדי שגם בו יהיו מספיק נקודות."""
    bucket = max(1, int(rate * BUCKET_SECONDS))
    maxima: List[np.ndarray] = []
    head: List[np.ndarray] = []   # השניות הראשונות, לקובץ קצר
    total = 0
    pending = b""
    while True:
        data = stream.read(bucket * _READ_BUCKETS * channels * 2)
        chunk = pending + data
        whole = len(chunk) if not data else len(chunk) - len(chunk) % (bucket * channels * 2)
        whole -= whole % (channels * 2)
        pending = chunk[whole:]
        samples: Any = np.frombuffer(chunk[:whole], dtype="<i2").astype(np.int32)
        if channels > 1:
            samples = samples.reshape(-1, channels).sum(axis=1) // channels
        samples = np.abs(samples)
        if samples.size:
            if total < bucket * points:
                head.append(samples)
            total += samples.size
            maxima.append(np.maximum.reduceat(samples, np.arange(0, samples.size, bucket)))
        if not data:
            break
    if not total:
        return {"peaks": [], "max_peak": 0, "full_scale": FULL_SCALE, "duration": 0.0}
    source = np.concatenate(maxima)
    if source.size < points:
        source = np.concatenate(head)
    edges = np.linspace(0, source.size, min(points, source.size) + 1).astype(int)[:-1]
    peaks = [int(p) for p in np.maximum.reduceat(source, edges)]
    return {"peaks": peaks, "max_peak": max(peaks), "full_scale": FULL_SCALE, "duration": total / rate}


def _from_wav(path: str) -> Dict[str, Any]:
    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2:
            raise wave.Error("not 16 bit")
        size = w.getnchannels() * 2

        class Frames:
            def read(self, count: int) -> bytes:
                return w.readframes(count // size)
        return _peaks_of(Frames(), w.getframerate(), w.getnchannels())


def _from_ffmpeg(path: str) -> Dict[str, Any]:
    cmd = [get_ffmpeg_exe(), "-v", "error", "-nostdin", "-i", path, "-map", "0:a:0", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"]
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errors, creationflags=NO_WINDOW_FLAGS)
        child_guard.tie_to_this_process(process)
        try:
            out: BinaryIO = process.stdout   # type: ignore[assignment]
            result = _peaks_of(out, RATE)
        finally:
            if process.stdout:
                process.stdout.close()
            if process.poll() is None:
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        errors.seek(0)
        message = errors.read(2000).decode("utf-8", "replace").strip()
    if not result["peaks"]:
        raise WaveformError(message.splitlines()[-1][:300] if message else "אין פס קול בקובץ.")
    return result   # קובץ שנקטע באמצע: מה שנקרא ממנו עדיין שימושי


def read_waveform(path: str) -> Dict[str, Any]:
    """{"peaks": עד 700 שיאים (0 עד full_scale), "max_peak", "full_scale", "duration" בשניות}. WaveformError כשאין מה לצייר."""
    if path.lower().endswith(".wav"):
        try:
            return _from_wav(path)
        except (wave.Error, EOFError):
            pass   # WAV של 24 או 32 ביט - דרך ffmpeg
    try:
        return _from_ffmpeg(path)
    except OSError as e:
        raise WaveformError(f"אי אפשר להפעיל את ffmpeg: {e}") from e
