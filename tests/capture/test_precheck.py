# tests/capture/test_precheck.py
#
# utils/capture/precheck.py ו-RecorderManager.precheck: מה נבדק לפני הקלטה, ומה המשתמש מקבל כשמשהו לא תקין. ההתקנים מדומים;
# פתיחת פריים נבדקת עם ffmpeg אמיתי על מקור lavfi.
from collections import namedtuple

import pytest

from tests.capture.test_manager import _manager
from tests.media_support import needs_ffmpeg
from utils.capture import devices as dv
from utils.capture import manager as mg
from utils.capture import precheck
from utils.capture.engine import CaptureError
from utils.shared.ffmpeg_locator import get_ffmpeg_exe

Usage = namedtuple("Usage", "total used free")


def _states(checks):
    return {check["id"]: check["state"] for check in checks}


def test_disk_space_is_explained():
    def state(gb):
        return precheck.disk("x", lambda _folder: Usage(0, 0, int(gb * precheck.GB)))
    assert state(200)["state"] == "ok" and not state(200)["fix"]
    assert state(9)["state"] == "warn" and "30 דקות" in state(9)["fix"]
    assert state(0.5)["state"] == "fail"

    def gone(_folder):
        raise OSError("no drive")
    assert precheck.disk("x", gone)["state"] == "fail"


def test_a_screen_falls_back_and_a_missing_one_fails():
    assert precheck.screen("ffmpeg", 0, luma=lambda exe, source, *a: 90.0)["state"] == "ok"
    assert precheck.screen("ffmpeg", 0, luma=lambda exe, source, *a: 90.0 if "gdigrab" in source else None)["state"] == "warn"
    assert precheck.screen("ffmpeg", 3, luma=lambda exe, source, *a: 90.0 if "gdigrab" in source else None)["state"] == "fail"


def test_a_black_picture_points_at_hdcp():
    settings = mg.clean_settings({"source": "device", "device_video": "HD60 X", "console": "ps5"})
    black = precheck.card("ffmpeg", settings, ["HD60 X"], luma=lambda *a: 16.0)
    assert black["state"] == "warn" and "HDCP" in black["fix"]
    assert precheck.card("ffmpeg", settings, ["HD60 X"], luma=lambda *a: 80.0)["state"] == "ok"
    assert precheck.card("ffmpeg", settings, ["HD60 X"], luma=lambda *a: None)["state"] == "fail"
    assert precheck.card("ffmpeg", settings, [], luma=lambda *a: 80.0)["state"] == "fail"


def test_a_muted_microphone_is_a_warning():
    def mic(peak, names=("Mic",)):
        return precheck.audio_device("mic", "מיקרופון", "ffmpeg", "Mic", names, peak=lambda *a: peak)["state"]
    assert (mic(-20.0), mic(-91.0), mic(None), mic(-20.0, ())) == ("ok", "warn", "fail", "fail")


def test_the_volume_is_read_from_ffmpeg(monkeypatch):
    done = namedtuple("Done", "returncode stderr")
    monkeypatch.setattr(precheck, "_run", lambda cmd, flags: done(0, b"[Parsed_volumedetect_0 @ 1] max_volume: -23.4 dB\n"))
    assert precheck.peak_db("ffmpeg", "Mic") == -23.4
    monkeypatch.setattr(precheck, "_run", lambda cmd, flags: done(0, b"max_volume: -inf dB"))
    assert precheck.peak_db("ffmpeg", "Mic") == float("-inf")
    monkeypatch.setattr(precheck, "_run", lambda cmd, flags: None)
    assert precheck.peak_db("ffmpeg", "Mic") is None


def test_an_encoder_that_is_not_on_the_card_is_a_warning():
    assert precheck.encoder("hevc", ["-c:v", "hevc_nvenc"])["state"] == "ok"
    assert precheck.encoder("av1", ["-c:v", "libx264"])["state"] == "warn"
    assert precheck.encoder("h264", ["-c:v", "libx264"])["state"] == "ok"


@needs_ffmpeg
def test_the_brightness_of_a_real_frame():
    white = precheck.frame_luma(get_ffmpeg_exe(), ["-f", "lavfi", "-i", "color=white:s=320x180:r=30"], skip=5)
    black = precheck.frame_luma(get_ffmpeg_exe(), ["-f", "lavfi", "-i", "color=black:s=320x180:r=30"])
    assert white > 200 and black < precheck.BLACK_LUMA
    assert precheck.frame_luma(get_ffmpeg_exe(), ["-f", "lavfi", "-i", "no_such_source"]) is None


def test_the_manager_checks_what_the_settings_use(tmp_path, monkeypatch):
    manager = _manager(tmp_path)
    monkeypatch.setattr(dv, "list_devices", lambda exe, creationflags=0: [dv.Device("Mic", "audio", ""), dv.Device("Cam", "video", "")])
    monkeypatch.setattr(precheck, "disk", lambda folder: precheck.result("disk", "ok", folder))
    for name in ("screen", "card", "camera", "audio_device"):
        monkeypatch.setattr(precheck, name, lambda *a, _name=name: precheck.result(a[0] if _name == "audio_device" else _name, "ok", ""))
    manager.save_settings({"mic": "Mic", "facecam": "Cam", "game_audio": False})
    assert list(_states(manager.precheck())) == ["disk", "screen", "mic", "camera", "encoder"]
    manager.save_settings({"source": "device", "device_video": "Cam", "device_audio": "Mic", "mic": "", "facecam": ""})
    assert list(_states(manager.precheck())) == ["disk", "card", "card_audio", "encoder"]
    monkeypatch.setattr(manager, "busy", lambda: True)
    with pytest.raises(CaptureError):
        manager.precheck()


def test_a_recording_does_not_start_on_a_full_drive(tmp_path, monkeypatch):
    manager = _manager(tmp_path)
    monkeypatch.setattr(precheck, "disk", lambda folder: precheck.result("disk", "fail", "מקום פנוי: 0 GB", "פנה מקום"))
    monkeypatch.setattr(manager.engine(), "start_record", lambda *a: pytest.fail("started"))
    with pytest.raises(CaptureError, match="פנה מקום"):
        manager.start_record()
