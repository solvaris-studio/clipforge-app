# גל הקול נקרא בזרימה (utils/media/waveform.py) - הקלטה ארוכה לא נטענת כולה לזיכרון
import tracemalloc
import wave

import numpy as np
import pytest

from tests.media_support import needs_ffmpeg
from utils.media import waveform


def _tone(seconds, rate, amplitude=10000):
    t = np.arange(int(seconds * rate)) / rate
    return (amplitude * np.sin(2 * np.pi * 440 * t)).astype("<i2")


def _wav(path, samples, rate, channels=1):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(samples.tobytes())
    return str(path)


def test_peaks_are_where_the_sound_is(tmp_path):
    rate = 8000
    samples = np.concatenate([np.zeros(rate * 50, "<i2"), _tone(50, rate), np.zeros(rate * 100, "<i2")])
    result = waveform.read_waveform(_wav(tmp_path / "a.wav", samples, rate))
    peaks = result["peaks"]
    assert len(peaks) == waveform.POINTS and result["duration"] == 200.0
    assert max(peaks[:170]) == 0 and max(peaks[360:]) == 0
    assert min(peaks[180:345]) > 9900 and result["max_peak"] == max(peaks) <= 10000


def test_a_short_file_still_has_enough_points(tmp_path):
    result = waveform.read_waveform(_wav(tmp_path / "s.wav", _tone(1, 8000), 8000))
    assert len(result["peaks"]) == waveform.POINTS and result["duration"] == 1.0


def test_stereo_is_mixed(tmp_path):
    left = _tone(2, 8000)
    both = np.column_stack([left, np.zeros_like(left)]).astype("<i2")
    result = waveform.read_waveform(_wav(tmp_path / "st.wav", both, 8000, channels=2))
    assert 4900 <= result["max_peak"] <= 5000 and result["duration"] == 2.0


def test_two_hours_do_not_fill_the_memory():
    class TwoHours:
        left = 2 * 3600 * waveform.RATE * 2

        def read(self, count):
            count = min(count, self.left)
            self.left -= count
            return b"\x10\x00" * (count // 2)

    tracemalloc.start()
    try:
        result = waveform._peaks_of(TwoHours(), waveform.RATE)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert result["duration"] == 7200 and set(result["peaks"]) == {16}
    assert peak < 80_000_000   # כל הדגימות יחד: 690MB


@needs_ffmpeg
def test_24_bit_wav_and_a_file_without_sound(tmp_path):
    import subprocess

    from utils.shared.ffmpeg_locator import get_ffmpeg_exe
    deep, silent = tmp_path / "deep.wav", tmp_path / "silent.mp4"
    base = [get_ffmpeg_exe(), "-y", "-v", "error", "-f", "lavfi", "-i"]
    subprocess.run([*base, "sine=d=3", "-c:a", "pcm_s24le", str(deep)], check=True)
    subprocess.run([*base, "color=s=64x64:d=1", str(silent)], check=True)
    assert abs(waveform.read_waveform(str(deep))["duration"] - 3) < 0.01
    with pytest.raises(waveform.WaveformError):
        waveform.read_waveform(str(silent))
