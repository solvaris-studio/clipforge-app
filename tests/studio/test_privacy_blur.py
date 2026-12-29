# tests/studio/test_privacy_blur.py
#
# 28.12.2026 (2.5): טשטוש פרטיות (utils/media/privacy_blur.py): פנים ואזורים, ברינדור אמיתי, ובעיקר - קליפ שהטשטוש שלו
# נכשל לא מיוצא.
import json
import os
import subprocess
import sys

import numpy as np
import pytest

from entrypoints import web_app
from tests import PROJECT_ROOT
from tests.media_support import needs_ffmpeg
from utils.media import privacy_blur as pb
from utils.shared.ffmpeg_locator import get_ffmpeg_exe
from utils.video.editor_model import compile_clip_edit
from utils.video.video_editor_batch import sanitize_batch_overrides
from utils.video.video_editor_filtergraph import build_edit_filter_complex
from utils.video.video_editor_scale import build_hybrid_gpu_prefix

SCRIPT = os.path.join(PROJECT_ROOT, "my_scripts", "video", "video_editor.py")
CORNER = {"x": 0.5, "y": 0.5, "w": 0.5, "h": 0.5}


def test_regions_are_clamped_and_broken_ones_are_dropped():
    raw = [{"x": -0.1, "y": 0.9, "w": 0.3, "h": 0.5, "start": 2, "end": 4}, {"x": 0, "y": 0, "w": 0, "h": 1}, {"x": "a"}, None,
           {"x": 0, "y": 0, "w": 1, "h": 1, "start": 5, "end": 5}, {"x": float("nan"), "y": 0, "w": 1, "h": 1}]
    assert pb.clean_regions(raw) == [{"x": 0.0, "y": 0.9, "w": 0.2, "h": 0.1, "start": 2.0, "end": 4.0}]


@pytest.mark.parametrize("text", ["{", '{"x":0}', '[{"x":0,"y":0,"w":0,"h":0}]'])
def test_regions_that_cannot_be_read_are_an_error_and_not_nothing(text):
    with pytest.raises(pb.PrivacyError):
        pb.parse_regions(text)
    assert pb.parse_regions("") == []


def test_a_face_that_is_missed_for_a_moment_stays_hidden():
    face = (0.4, 0.4, 0.1, 0.2)
    seen = [[face]] * 4 + [[]] * 5 + [[(0.45, 0.4, 0.1, 0.2)]] * 3
    tracks = pb.link(seen)
    assert len(tracks) == 1
    middle = pb.face_box(tracks[0], 0.7)
    assert middle[0] < 0.4 and middle[0] + middle[2] > 0.55                       # מכסה את שני המקומות
    assert pb.face_box(tracks[0], tracks[0][-1][0] + 0.4) and not pb.face_box(tracks[0], tracks[0][-1][0] + 0.6)


def test_two_faces_are_two_tracks():
    assert len(pb.link([[(0.1, 0.4, 0.1, 0.2), (0.7, 0.4, 0.1, 0.2)]] * 5)) == 2


def test_the_same_word_in_the_same_place_is_one_region():
    box = (0.1, 0.1, 0.1, 0.05)
    regions = pb.merge_seen([(0, []), (1, [box]), (2, [box]), (3, []), (9, [box])], 1.0)
    assert [(r.get("start", 0.0), r["end"]) for r in regions] == [(0.0, 3.0), (8.0, 10.0)]


def test_only_the_word_itself_is_marked():
    data = {"text": ["", "Hello", "PlayerOne:"], "left": [0, 10, 100], "top": [0, 10, 50], "width": [0, 50, 80], "height": [0, 20, 20]}
    (x, y, w, h), = pb._data_boxes(data, ["playerone"], (1000, 500))
    assert x == pytest.approx(0.093) and w == pytest.approx(0.094) and y < 0.1 and y + h > 0.14


def _noise_clip(path, *extra):
    subprocess.run([get_ffmpeg_exe(), "-y", "-v", "error", "-f", "lavfi", "-i", "nullsrc=s=320x180:r=30:d=4,geq=lum='255*mod(X+Y\\,2)':cb=128:cr=128",
                    *extra, "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv420p", str(path)], check=True)


def _frames(path, width, height, graph=None):
    cmd = [get_ffmpeg_exe(), "-v", "error", "-i", str(path)] + (["-filter_complex", graph, "-map", "[outv]"] if graph else [])
    raw = subprocess.run([*cmd, "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(-1, height, width)


def _detail(area):
    return float(np.abs(np.diff(area.astype(int), axis=1)).mean())


@needs_ffmpeg
@pytest.mark.parametrize("style", pb.STYLES)
def test_a_region_is_hidden_only_where_and_when_it_was_marked(tmp_path, style):
    clip = tmp_path / "clip.mp4"
    _noise_clip(clip)
    chain, _faces = pb.prepare(str(clip), 0.0, 4.0, 320, 180, get_ffmpeg_exe(), str(tmp_path), faces=False, regions=[{**CORNER, "start": 1.0, "end": 2.0}], style=style)
    graph, _maps = build_edit_filter_complex("", 30, privacy=chain)
    frames = _frames(clip, 320, 180, graph)
    assert len(frames) == 120
    for index in (0, 20, 75, 119):
        assert _detail(frames[index]) > 200
    for index in (30, 45, 59):
        assert _detail(frames[index][92:, 162:]) < 5 and _detail(frames[index][:88]) > 200 and _detail(frames[index][:, :158]) > 200


@needs_ffmpeg
def test_a_phone_clip_is_covered_after_its_rotation(tmp_path):
    flat, clip = tmp_path / "flat.mp4", tmp_path / "phone.mp4"
    _noise_clip(flat)
    subprocess.run([get_ffmpeg_exe(), "-y", "-v", "error", "-display_rotation", "90", "-i", str(flat), "-c", "copy", str(clip)], check=True)
    chain, _faces = pb.prepare(str(clip), 0.0, 4.0, 320, 180, get_ffmpeg_exe(), str(tmp_path), faces=False, regions=[{"x": 0, "y": 0, "w": 1, "h": 1}])
    graph, _maps = build_edit_filter_complex("", 30, privacy=chain)
    assert _detail(_frames(clip, 180, 320, graph)[50]) < 5


def test_the_cover_is_the_first_thing_in_the_chain():
    graph, _maps = build_edit_filter_complex("scale=1080:1920", 30, setpts_expr="setpts=PTS/2", orientation_filters=["hflip"],
                                             removal_region=(1, 1, 5, 5), follow_crop="crop=w=1", privacy="split[a]", deinterlace=True)
    order = [graph.index(name) for name in ("bwdif", "split[a]", "delogo", "crop=w=1", "hflip", "setpts=PTS/2", "scale=1080")]
    assert order == sorted(order)
    with pytest.raises(ValueError):
        build_edit_filter_complex("scale=1080:1920", 30, use_hwaccel=True, privacy="split[a]")


def test_a_mirror_stays_after_a_filter_that_sits_on_the_source_picture():
    everything = {"transpose_cuda", "bwdif_cuda", "scale_cuda"}
    gpu, orientation_on_gpu, _ = build_hybrid_gpu_prefix(["hflip"], False, 3840, 2160, 1920, 1080, available_filters=everything, source_coordinates=True)
    assert gpu == [] and not orientation_on_gpu
    assert build_hybrid_gpu_prefix(["hflip"], False, 3840, 2160, 1920, 1080, available_filters=everything)[1]


def _run(tmp_path, *args):
    (tmp_path / "in").mkdir(exist_ok=True)
    env = {**os.environ, "CLIPFORGE_DATA_DIR": str(tmp_path / "data"), "CLIPFORGE_WORKSPACE_DIR": str(tmp_path / "ws")}
    return subprocess.run([sys.executable, SCRIPT, "--input_dir", str(tmp_path / "in"), *args], cwd=str(tmp_path), env=env,
                          capture_output=True, text=True, encoding="utf-8", timeout=110)


def _outputs(tmp_path):
    return [os.path.join(root, name) for root, _dirs, names in os.walk(tmp_path / "ws") for name in names if name.endswith(".mp4")]


@needs_ffmpeg
def test_a_real_render_is_covered_and_an_older_uncovered_output_is_replaced(tmp_path):
    (tmp_path / "in").mkdir()
    _noise_clip(tmp_path / "in" / "clip.mp4")
    proc = _run(tmp_path, "--preserve-resolution", "--crf", "10")
    first, = _outputs(tmp_path)
    assert _detail(_frames(first, 320, 180)[30][92:, 162:]) > 100, proc.stdout
    proc = _run(tmp_path, "--preserve-resolution", "--crf", "10", "--blur-regions", json.dumps([CORNER]))
    assert "[SKIP]" not in proc.stdout, proc.stdout
    assert _detail(_frames(first, 320, 180)[30][92:, 162:]) < 8
    assert "[SKIP]" in _run(tmp_path, "--preserve-resolution", "--crf", "10", "--blur-regions", json.dumps([CORNER])).stdout


@needs_ffmpeg
def test_when_faces_cannot_be_checked_nothing_is_exported(tmp_path, monkeypatch):
    clip = tmp_path / "clip.mp4"
    _noise_clip(clip)
    from utils.media import face_track
    monkeypatch.setattr(face_track, "FACE_MODEL_PATH", str(tmp_path / "missing.onnx"))
    with pytest.raises(pb.PrivacyError):
        pb.prepare(str(clip), 0.0, 4.0, 320, 180, get_ffmpeg_exe(), str(tmp_path), faces=True, regions=[])
    with pytest.raises(pb.PrivacyError):
        pb.prepare(str(tmp_path / "gone.mp4"), 0.0, 4.0, 320, 180, get_ffmpeg_exe(), str(tmp_path), faces=False, regions=[CORNER])


@needs_ffmpeg
def test_broken_regions_stop_the_run_and_joining_clips_refuses_the_blur(tmp_path):
    (tmp_path / "in").mkdir()
    _noise_clip(tmp_path / "in" / "clip.mp4")
    broken = _run(tmp_path, "--blur-regions", "[{}]")
    joined = _run(tmp_path, "--blur-faces", "--concat-files", '["clip.mp4", "clip.mp4"]')
    assert broken.returncode == 1 and joined.returncode == 1, broken.stdout + joined.stdout
    assert _outputs(tmp_path) == []


def test_one_clip_can_have_its_own_regions_or_none():
    clean = sanitize_batch_overrides({"a.mp4": compile_clip_edit({"blur_regions": [CORNER]}), "b.mp4": compile_clip_edit({"blur_regions": []})})
    assert clean == {"a.mp4": {"blur_regions": [CORNER]}, "b.mp4": {"blur_regions": []}}


def test_the_studio_sends_the_blur():
    args = web_app._build_extra_args("video_editor.py", {"blur_faces": True, "blur_style": "solid", "blur_regions": json.dumps([CORNER])})
    assert "--blur-faces" in args and args[args.index("--blur-style") + 1] == "solid"
    assert json.loads(args[args.index("--blur-regions") + 1]) == [CORNER]
    assert not any(str(a).startswith("--blur-") for a in web_app._build_extra_args("video_editor.py", {"blur_faces": False, "blur_regions": "[]", "blur_style": "solid"}))


@needs_ffmpeg
@pytest.mark.parametrize("mask_seconds", [2.0, 9.0])
def test_the_cover_never_changes_the_length_and_never_ends_early(tmp_path, mask_seconds):
    clip = tmp_path / "clip.mp4"
    _noise_clip(clip)
    chain, _faces = pb.prepare(str(clip), 0.0, mask_seconds, 320, 180, get_ffmpeg_exe(), str(tmp_path), faces=False, regions=[CORNER])
    frames = _frames(clip, 320, 180, build_edit_filter_complex("", 30, privacy=chain)[0])
    assert len(frames) == 120 and _detail(frames[-1][92:, 162:]) < 5


@needs_ffmpeg
def test_a_moving_face_is_really_found_and_hidden(tmp_path):
    import cv2
    still = np.full((720, 1280, 3), (120, 110, 90), np.uint8)                     # פנים מצוירות שהמודל האמיתי מזהה
    cv2.ellipse(still, (640, 300), (135, 160), 0, 0, 360, (30, 40, 60), -1)
    cv2.ellipse(still, (640, 360), (110, 150), 0, 0, 360, (140, 175, 225), -1)
    for side in (-42, 42):
        cv2.ellipse(still, (640 + side, 335), (20, 10), 0, 0, 360, (245, 245, 245), -1)
        cv2.circle(still, (640 + side, 335), 9, (40, 50, 70), -1)
        cv2.line(still, (640 + side - 22, 312), (640 + side + 22, 310), (40, 50, 70), 6)
    cv2.line(still, (640, 340), (630, 385), (105, 135, 185), 4)
    cv2.ellipse(still, (640, 430), (36, 13), 0, 0, 360, (90, 90, 190), -1)
    assert cv2.imwrite(str(tmp_path / "face.png"), cv2.GaussianBlur(still, (9, 9), 0))
    clip = tmp_path / "face.mp4"
    subprocess.run([get_ffmpeg_exe(), "-y", "-v", "error", "-loop", "1", "-i", str(tmp_path / "face.png"), "-t", "2", "-r", "30",
                    "-vf", "crop=1000:700:'100+90*sin(3*t)':10", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip)], check=True)
    chain, faces = pb.prepare(str(clip), 0.0, 2.0, 1000, 700, get_ffmpeg_exe(), str(tmp_path), faces=True, regions=[])
    assert faces == 1
    before, after = _frames(clip, 1000, 700), _frames(clip, 1000, 700, build_edit_filter_complex("", 30, privacy=chain)[0])
    for index in range(0, 60, 10):
        left = int(540 - 90 * np.sin(3 * index / 30))                              # העיניים בפריים הזה
        eyes = slice(300, 350), slice(left - 65, left + 65)
        assert _detail(before[index][eyes]) > 2.5 and _detail(after[index][eyes]) < 0.3 * _detail(before[index][eyes])
