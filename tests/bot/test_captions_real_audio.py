# tests/bot/test_captions_real_audio.py
#
# 29.12.2026 (2.5): the other caption tests replace faster-whisper with a fake, so a PyAV version that faster-whisper cannot
# open files with passed them all, and 2.0.1 was released with automatic captions that always failed. Here the real
# faster-whisper decodes a real file. No speech model is needed.
import subprocess

import pytest

from tests.media_support import needs_ffmpeg
from utils.shared.ffmpeg_locator import get_ffmpeg_exe


@needs_ffmpeg
@pytest.mark.parametrize("layout", ["mono", "stereo", "5.1"])
def test_faster_whisper_decodes_the_audio_of_a_real_clip(tmp_path, layout):
    from faster_whisper.audio import decode_audio
    clip = tmp_path / "clip.mp4"
    subprocess.run([get_ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "color=size=64x64:duration=1:rate=10",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-af", f"aformat=channel_layouts={layout}",
                    "-c:v", "libx264", "-c:a", "aac", "-shortest", str(clip)], check=True)
    audio = decode_audio(str(clip))
    assert 0.9 < len(audio) / 16000 < 1.2 and abs(audio).max() > 0.01
