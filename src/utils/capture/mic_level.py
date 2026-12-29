# utils/capture/mic_level.py
#
# 29.12.2026 (2.5): the live level of a microphone for the meter on the recording page. ffmpeg opens the device exactly as the
# recording does (DirectShow), and every tenth of a second becomes one peak value in dB. Nothing is written to disk.
import array
import asyncio
import math
import subprocess
from typing import Any, AsyncIterator, Callable, List

RATE = 8000
CHUNK_BYTES = RATE // 10 * 2     # 0.1 s of mono 16 bit
MAX_SECONDS = 60                 # the meter turns itself off, so a forgotten tab does not keep the microphone open
FLOOR_DB = -90


def command(ffmpeg_exe: str, name: str) -> List[str]:
    if not name or ":" in name:   # ":" would add a second device to the DirectShow input
        raise ValueError("המיקרופון לא תקין")
    return [ffmpeg_exe, "-hide_banner", "-loglevel", "error", "-f", "dshow", "-audio_buffer_size", "50", "-i", f"audio={name}",
            "-t", str(MAX_SECONDS), "-ac", "1", "-ar", str(RATE), "-f", "s16le", "pipe:1"]


def peak_db(chunk: bytes) -> int:
    samples = array.array("h", chunk[: len(chunk) // 2 * 2])
    peak = max((abs(s) for s in samples), default=0)
    return max(FLOOR_DB, round(20 * math.log10(peak / 32768))) if peak else FLOOR_DB


async def levels(cmd: List[str], creationflags: int = 0, popen: Callable[..., Any] = subprocess.Popen) -> AsyncIterator[bytes]:
    """One line with a dB value for every tenth of a second. Closing the stream (the user turned the meter off) stops ffmpeg."""
    process = popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, creationflags=creationflags)
    try:
        while True:
            chunk = await asyncio.to_thread(process.stdout.read, CHUNK_BYTES)
            if not chunk:
                return
            yield f"{peak_db(chunk)}\n".encode()
    finally:
        process.kill()
        process.stdout.close()
        process.wait()
