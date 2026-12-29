# tests/studio/test_follow_crop.py
#
# 28.12.2026 (2.5): חיתוך לאורך שעוקב אחרי הפעולה (utils/media/follow_crop.py), והדרך שלו לרנדרר ולעריכת קליפ.
import subprocess

import numpy as np
import pytest

from entrypoints import web_app
from tests.media_support import needs_ffmpeg
from utils.media import follow_crop as fc
from utils.media import shorts_layout
from utils.shared.ffmpeg_locator import get_ffmpeg_exe
from utils.video.editor_model import compile_clip_edit
from utils.video.video_editor_batch import sanitize_batch_overrides
from utils.video.video_editor_filtergraph import build_edit_filter_complex


def _still(x, seconds):
    return [x] * int(seconds * fc.SAMPLE_FPS)


def test_the_frame_stands_still_until_the_action_leaves():
    wobble = [0.5 + 0.03 * (-1) ** i for i in range(40)]
    places = {x for _, x in fc.plan(wobble, [], 10.0)}
    assert len(places) == 1 and places.pop() == pytest.approx(0.5, abs=0.031)


def test_one_burst_does_not_move_the_frame():
    samples = _still(0.3, 5)
    samples[10] = 0.95
    assert {x for _, x in fc.plan(samples, [], 5.0)} == {0.3}


def test_it_pans_to_where_the_action_went():
    keys = fc.plan(_still(0.2, 4) + _still(0.8, 4), [], 8.0)
    assert fc.position(keys, 3.0) == 0.2 and fc.position(keys, 5.5) == 0.8
    moving = [fc.position(keys, 3.0 + i / 60) for i in range(150)]
    assert moving == sorted(moving) and max(b - a for a, b in zip(moving, moving[1:])) < 0.03     # תנועה, לא קפיצה


def test_a_scene_change_jumps_and_does_not_pan():
    keys = fc.plan(_still(0.2, 4) + _still(0.8, 4), [4.0], 8.0)
    assert fc.position(keys, 3.99) == 0.2 and fc.position(keys, 4.0) == 0.8


def test_a_gap_keeps_the_place_and_no_action_at_all_is_none():
    keys = fc.plan(_still(0.3, 2) + _still(None, 3) + _still(0.3, 2), [], 7.0)
    assert {x for _, x in keys} == {0.3}
    assert fc.plan(_still(None, 5), [2.0], 5.0) is None


def test_a_long_video_with_many_moves_stays_under_the_command_line_limit():
    samples = [x for i in range(600) for x in _still(0.1 if i % 2 else 0.9, 3)]
    keys = fc.plan(samples, [i * 3.0 for i in range(1, 600)], 1800.0)
    assert len(keys) <= fc.MAX_KEYS and len(fc.crop_filter(keys, 1080, 1920)) < 28_000


def test_shift_moves_a_path_to_the_trimmed_part():
    keys = [(0.0, 0.2), (4.0, 0.2), (5.0, 0.8), (20.0, 0.8)]
    assert fc.shift(keys, 4.5, 3.0) == [(0.0, 0.5), (0.5, 0.8), (3.0, 0.8)]


@pytest.mark.parametrize("raw, expected", [
    ([[2, 0.5], [1, 7], ["x", 1], [3], None, [float("nan"), 0.1], [4, float("nan")], [-1, 0.2]], [(1.0, 1.0), (2.0, 0.5)]),
    ("[[1, 0.5]]", []), (None, []), ({}, []),
])
def test_a_hand_edited_path_is_cleaned(raw, expected):
    assert fc.clean_path(raw) == expected


def _clip(path):
    """ריבוע לבן רועד: 3 שניות משמאל, עובר ימינה, ואז סצנה אחרת שבה הוא באמצע-שמאל."""
    ffmpeg = get_ffmpeg_exe()
    x = "'if(lt(t\\,3)\\,40\\,if(lt(t\\,3.5)\\,40+960*(t-3)\\,520))+6*sin(25*t)'"
    subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", "color=0x203040:s=640x360:r=30:d=6", "-f", "lavfi", "-i", "color=white:s=60x60:r=30:d=6",
                    "-f", "lavfi", "-i", "color=0xa06020:s=640x360:r=30:d=3", "-f", "lavfi", "-i", "color=white:s=60x60:r=30:d=3",
                    "-filter_complex", f"[0][1]overlay=x={x}:y=150[a];[2][3]overlay=x='120+6*sin(25*t)':y=150[b];[a][b]concat=n=2:v=1[v]",
                    "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", path], check=True)


@needs_ffmpeg
def test_the_action_stays_inside_the_vertical_frame_through_a_real_render(tmp_path):
    clip = str(tmp_path / "clip.mp4")
    _clip(clip)
    keys = fc.track(clip, 0.0, 9.0, get_ffmpeg_exe(), 640, 360)
    assert fc.track(clip, 0.0, 9.0, "no-such-ffmpeg", 640, 360) == keys                     # מהמטמון
    graph, maps = build_edit_filter_complex("scale=202:360", 30, follow_crop=fc.crop_filter(keys, 1080, 1920))
    raw = subprocess.run([get_ffmpeg_exe(), "-v", "error", "-i", clip, "-filter_complex", graph, "-map", "[outv]", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 360, 202)
    for second in (1.0, 2.5, 4.5, 5.9, 6.1, 8.0):
        columns = np.nonzero((frames[int(second * 30)] > 200).sum(axis=0) > 20)[0]
        assert len(columns) >= 55, f"הריבוע יצא מהמסגרת בשנייה {second}"


def test_the_crop_comes_before_everything_that_changes_time_or_turns_the_picture():
    graph, _ = build_edit_filter_complex("scale=1080:1920", 30, setpts_expr="setpts=PTS/2", orientation_filters=["hflip"],
                                         silence_removal_intervals=[(1.0, 2.0)], follow_crop="crop=w=1")
    assert graph.index("crop=w=1") < min(graph.index(name) for name in ("hflip", "select=", "setpts=PTS/2", "scale=1080"))


def test_a_clip_path_reaches_the_renderer():
    assert sanitize_batch_overrides({"a.mp4": compile_clip_edit({"crop_path": [[0, 0.2], [3, 2]]})}) == {"a.mp4": {"crop_path": [[0.0, 0.2], [3.0, 1.0]]}}
    assert compile_clip_edit({"crop_path": []}) == {}


@pytest.mark.parametrize("fields", [{"vertical": True}, {"aspect": "1:1"}, {"aspect": "4:5"}, {"dual_output": True}, {"fit": "crop"}])
def test_the_studio_sends_it_for_every_cropped_shape(fields):
    args = web_app._build_extra_args("video_editor.py", {**fields, "smart_crop": True, "smart_crop_follow": True})
    assert "--smart-crop" in args and "--smart-crop-follow" in args


def test_nothing_is_sent_for_a_shape_that_is_not_cropped():
    assert "--smart-crop" not in web_app._build_extra_args("video_editor.py", {"smart_crop": True, "smart_crop_follow": True})


def test_a_short_from_a_long_recording_follows_only_the_game():
    keys = [(0.0, 0.2), (2.0, 0.2), (3.0, 0.8)]
    command = shorts_layout.build_command("ffmpeg", "in.mkv", 10, 30, "out.mp4", layout="facecam", has_cam=True, follow=keys, tonemap=True)
    cam, game, _stack = command[command.index("-filter_complex") + 1].split(";")
    path = fc.crop_filter(keys, shorts_layout.W, shorts_layout.GAME_H)
    assert game.startswith("[0:v:0]" + path + ",") and "tonemap" in game and path not in cam
    assert "crop=w=" not in " ".join(shorts_layout.build_command("ffmpeg", "in.mkv", 10, 30, "out.mp4"))
