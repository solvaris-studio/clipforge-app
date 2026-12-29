# tests/capture/test_screens_and_mic_level.py
#
# 29.12.2026 (2.5): the screen list and the microphone meter, without a real screen or device.
import array
import asyncio
import io
import subprocess

import pytest

from utils.capture import mic_level, screens


def test_peak_is_measured_in_db_and_never_goes_under_the_floor():
    loud = array.array("h", [0, 16384, -32768]).tobytes()
    assert mic_level.peak_db(loud) == 0
    assert mic_level.peak_db(array.array("h", [3277]).tobytes()) == -20
    assert mic_level.peak_db(b"\0" * 100) == mic_level.peak_db(b"") == mic_level.FLOOR_DB
    assert mic_level.peak_db(b"\0\x40\x01") == -6              # an odd last byte is ignored


@pytest.mark.parametrize("name", ["", "Mic:video=Camera"])
def test_only_one_named_device_is_opened(name):
    with pytest.raises(ValueError):
        mic_level.command("ffmpeg", name)


class _Process:
    def __init__(self, data):
        self.stdout, self.killed = io.BytesIO(data), False

    def kill(self):
        self.killed = True

    def wait(self):
        return 0


def test_every_chunk_becomes_a_line_and_closing_stops_ffmpeg():
    process = _Process(b"\0" * mic_level.CHUNK_BYTES * 3)

    async def read_one():
        stream = mic_level.levels(["ffmpeg"], popen=lambda *_a, **_k: process)
        first = await stream.__anext__()
        await stream.aclose()
        return first

    assert asyncio.run(read_one()) == b"-90\n"
    assert process.killed and process.stdout.closed


def test_a_screen_that_does_not_open_has_no_picture(monkeypatch):
    seen = []

    def run(cmd, **_kwargs):
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 1, b"", b"")

    monkeypatch.setattr(screens.subprocess, "run", run)
    assert screens.picture("ffmpeg", 3) is None
    assert "ddagrab=output_idx=3" in " ".join(seen[0])
    monkeypatch.setattr(screens.subprocess, "run", lambda *_a, **_k: (_ for _ in ()).throw(subprocess.TimeoutExpired("ffmpeg", 1)))
    assert screens.picture("ffmpeg", 0) is None


def test_the_list_is_empty_when_windows_does_not_answer(monkeypatch):
    monkeypatch.setattr(screens, "_call", lambda *_a: -1)
    assert screens.list_screens() == []
