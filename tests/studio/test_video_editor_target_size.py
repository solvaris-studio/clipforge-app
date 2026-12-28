# tests/studio/test_video_editor_target_size.py
#
# 28.12.2026 (2.5): יעד גודל קובץ (Discord) נשמר גם בשלבים שמקודדים שוב את הפלט - כתוביות, intro/outro, boomerang - והודעה
# כשהסרטון ארוך מדי ליעד. ו---hwaccel-decode בלי כרטיס NVIDIA לא מפיל את הקבצים. בלי ffmpeg אמיתי.
import pytest

from tests import video_editor_golden as golden

NO_NVIDIA = {"nvenc": [], "amf": ["hevc"], "qsv": [], "cpu": ["hevc"]}


def _module(tmp_path, flags, backends=None):
    golden._prepare_files(str(tmp_path))
    return golden._load(str(tmp_path), flags, 900, backends)


def _kbps(args):
    return int(args[args.index("-b:v") + 1].rstrip("k"))


def test_captions_and_bumpers_keep_the_target_size(tmp_path):
    module = _module(tmp_path, ["--target-size-mb", "9.5", "--keep-audio"])
    short, long = module.reencode_codec_args(None, 30.0), module.reencode_codec_args(None, 60.0)
    assert "-crf" not in short and _kbps(short) == int(9.5 * 8192 / 30 - 128)
    assert _kbps(long) < _kbps(short) / 1.9                       # boomerang / intro מאריכים - הביטרייט יורד בהתאם
    hevc = _module(tmp_path, ["--target-size-mb", "9.5", "--codec", "hevc"]).reencode_codec_args(None, 30.0)
    assert "hevc_nvenc" in hevc and "-cq" not in hevc and _kbps(hevc) == int(9.5 * 8192 / 30)


def test_without_a_target_the_quality_settings_stay(tmp_path):
    module = _module(tmp_path, [])
    assert module.reencode_codec_args(None, 30.0) == module.get_codec_args("h264", preset=None, cq=None, backend="nvenc")


def test_the_captions_step_gets_the_target_bitrate(tmp_path, monkeypatch):
    from utils.media import captions
    seen = {}
    monkeypatch.setattr(captions, "burn_captions", lambda path, **kwargs: seen.update(kwargs))
    module = _module(tmp_path, ["--target-size-mb", "9.5", "--keep-audio", "--captions"])
    module.maybe_burn_captions("out.mp4", duration=30.0)
    assert _kbps(seen["video_codec_args"]) == int(9.5 * 8192 / 30 - 128)


@pytest.mark.parametrize("backends,kept", [(NO_NVIDIA, False), (dict(NO_NVIDIA, nvenc=["hevc"]), True)])
def test_gpu_decoding_needs_an_nvidia_card(tmp_path, monkeypatch, capsys, backends, kept):
    monkeypatch.setenv("CLIPFORGE_ENCODER_BACKEND", "auto")
    module = _module(tmp_path, ["--hwaccel-decode"], backends)
    assert module.HWACCEL_DECODE is kept
    assert ("לא נמצא כרטיס NVIDIA" in capsys.readouterr().out) is not kept


def test_the_discord_presets_leave_room_below_the_limit():
    from utils.video.editor_model import TARGET_PRESETS
    assert TARGET_PRESETS["discord"]["fields"]["target_size_mb"] <= 10 * 0.95
    assert TARGET_PRESETS["discord_50"]["fields"]["target_size_mb"] <= 50 * 0.95
