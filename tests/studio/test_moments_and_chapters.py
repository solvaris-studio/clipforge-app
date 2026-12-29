# tests/studio/test_moments_and_chapters.py
#
# 28.12.2026 (2.5): בחירת הרגעים לפני "הקלטה ארוכה לכמה שורטס" (moment_finder.parse_picks, routes/moments.py, 32-moments.js)
# והצעת פרקים (utils/media/auto_chapters.py).
import json
import os
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from entrypoints import web_app
from tests import PROJECT_ROOT
from tests.media_support import needs_ffmpeg
from utils.media import auto_chapters
from utils.capture import marks
from utils.media.moment_finder import Moment, find_moments, marked_moments, parse_picks, with_marked
from utils.shared.ffmpeg_locator import get_ffmpeg_exe

LOUD, TALK, QUIET = -4.0, -20.0, -60.0


def _track(seconds, quiet=(), loud=()):
    levels = [TALK] * int(seconds * 10)
    for start, end in quiet:
        levels[int(start * 10):int(end * 10)] = [QUIET] * int((end - start) * 10)
    for t in loud:
        levels[int(t * 10)] = LOUD
    return levels


# --- פרקים ---

def test_chapters_start_after_a_pause_and_name_the_strong_moment():
    levels = _track(600, quiet=[(196, 200), (396, 400)], loud=[215])
    chapters = auto_chapters.suggest(levels, cuts=[200.5])
    starts = [c["start"] for c in chapters]
    assert starts[0] == 0 and 200.0 in starts and 400.0 in starts
    assert next(c for c in chapters if c["start"] == 200.0)["kind"] == "moment"
    assert all(b - a >= 10 for a, b in zip(starts, starts[1:])) and 600 - starts[-1] >= 10


def test_many_scene_cuts_do_not_crowd_the_beginning():
    chapters = auto_chapters.suggest(_track(1500), cuts=[float(t) for t in range(2, 1500, 4)])
    starts = [c["start"] for c in chapters]
    assert len(starts) == 10 and starts[-1] > 1100


def test_nothing_to_split_by_gives_no_chapters():
    assert auto_chapters.suggest(_track(600), []) == []
    assert auto_chapters.suggest(_track(40, quiet=[(18, 22)]), [20.0]) == []


def test_chapters_follow_what_stays_in_the_output():
    levels, cuts = auto_chapters.kept_timeline(_track(300, quiet=[(196, 200)]), [50.0, 120.0, 250.0], trim_start=100, trim_duration=180, removed=[(0, 30)])
    assert len(levels) == 1500 and cuts == [120.0]           # 100+30=130 -> 0; החיתוך של 120 הוסר
    fast = auto_chapters.suggest(levels, cuts, speed=2)
    assert [c["start"] for c in fast][:2] == [0.0, 35.0]      # 200 במקור -> 70 -> במהירות כפולה 35


def test_every_marked_moment_gets_a_chapter():
    levels = _track(600, quiet=[(196, 200)])
    chapters = auto_chapters.suggest(levels, [], marked=[90.0, 215.0, 218.0])
    assert {"start": 80.0, "kind": "moment"} in chapters       # בלי גבול טבעי - 10 שניות לפני הסימון
    assert {"start": 200.0, "kind": "moment"} in chapters      # סוף השקט שלפני הסימון; הסימון השני באותו מקום לא מוסיף
    many = auto_chapters.suggest(levels, [], marked=[float(t) for t in range(30, 590, 30)])
    assert sum(c["kind"] == "moment" for c in many) == 19      # יותר מהמספר הרגיל של פרקים


# --- רגעים שסומנו בזמן ההקלטה ---

def test_marked_moments_come_first_and_the_strong_ones_fill_the_rest():
    levels = _track(300, loud=[60, 100, 210])
    marked = marked_moments([105.0, 107.0, 999.0], levels, -20.0, 300, 30)
    assert marked == [Moment(81.0, 111.0, 100.0, 16.0)]        # הסימון ב-80% מהקליפ, והשיא האמיתי בתוכו
    found = find_moments(levels, -20.0, 300, count=5, threshold_offset_db=10)
    assert [m.peak for m in with_marked(marked, found, 2)] == [60.0, 100.0]
    assert with_marked(marked, found, 0) == marked
    assert marked_moments([5.0], [], 0.0, 20, 30) == [Moment(0.0, 20, 5.0, 0.0)]     # בלי שמע, וקובץ קצר מהקליפ


# --- הרגעים שנבחרו ---

def test_picks_are_checked():
    good = [10, 40, 31, 12.5]
    picks = parse_picks(json.dumps({"a.mp4": [good, [5, 4, 4, 1], ["x", 2, 3, 4], [0, 900, 1, 1], [1, 2]], "..\\b.mp4": [good], "c.mp4": "no"}))
    assert picks == {"a.mp4": [Moment(10, 40, 31, 12.5)]}
    assert parse_picks("{broken") == {} and parse_picks(None) == {} and parse_picks({"a": [[0, float("nan"), 1, 1]]}) == {}


def test_the_studio_passes_the_picked_moments():
    args = web_app._build_extra_args("long_to_shorts.py", {"ls_moments": {"קליפ.mp4": [[1, 11, 8, 20]]}})
    assert args[0] == "--moments" and json.loads(args[1]) == {"קליפ.mp4": [[1.0, 11.0, 8.0, 20.0]]}
    assert web_app._build_extra_args("long_to_shorts.py", {"ls_moments": None}) == []
    # בחירה שכולה לא תקינה לא הופכת בשקט לבחירה אוטומטית
    assert web_app._build_extra_args("long_to_shorts.py", {"ls_moments": {"a.mp4": [[5, 1, 1, 1]]}}) == ["--moments", "{}"]


@pytest.fixture
def recording(tmp_path):
    path = tmp_path / "session.mp4"
    volume = "volume='if(between(t,20,20.4),1,0.02)+if(between(t,50,50.4),0.6,0)':eval=frame"
    subprocess.run([get_ffmpeg_exe(), "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=navy:s=320x180:r=10:d=70", "-f", "lavfi", "-i", "sine=f=440:d=70",
                    "-af", volume, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)
    (tmp_path / "other.mp4").write_bytes(path.read_bytes())
    return tmp_path


@needs_ffmpeg
def test_only_the_picked_moments_are_rendered(recording):
    def run(moments):
        return subprocess.run([sys.executable, os.path.join(PROJECT_ROOT, "my_scripts", "video", "long_to_shorts.py"), "--input_dir", str(recording),
                               "--dry-run", "--moments", json.dumps(moments)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    result = run({"session.mp4": [[30, 40, 35, 9], [500, 520, 510, 9]]})
    assert result.returncode == 0 and "session #1: 30-40" in result.stdout, result.stdout + result.stderr
    assert "session #2" not in result.stdout and "other" not in result.stdout and "1 רגעים שנבחרו מחוץ לאורך" in result.stdout
    assert run({"gone.mp4": [[1, 10, 5, 5]]}).returncode == 1


@needs_ffmpeg
def test_a_marked_moment_is_rendered_without_picking(recording):
    (recording / "other.mp4").unlink()
    marks.write(str(recording / "session.mp4"), [36.0])
    result = subprocess.run([sys.executable, os.path.join(PROJECT_ROOT, "my_scripts", "video", "long_to_shorts.py"), "--input_dir", str(recording),
                             "--dry-run", "--count", "1", "--length", "10"], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert "session #1: 28-38" in result.stdout and "session #2" not in result.stdout, result.stdout + result.stderr


@needs_ffmpeg
def test_the_server_lists_files_and_scores_their_moments(recording):
    client = TestClient(web_app.app)
    client.cookies.set("web_app_token", web_app.ACCESS_TOKEN)
    files = client.get("/api/long_shorts/files", params={"folder": str(recording)}).json()["files"]
    assert files == ["other.mp4", "session.mp4"]
    data = client.get("/api/long_shorts/moments", params={"folder": str(recording), "file": "session.mp4", "length": 10, "threshold": 6}).json()
    assert [round(m[2]) for m in data["moments"]] == [20, 50] and data["moments"][0][3] > data["moments"][1][3]
    assert client.get("/api/long_shorts/moments", params={"folder": str(recording), "file": "../x.mp4"}).status_code == 404
    assert client.get("/api/long_shorts/files", params={"folder": str(recording / "none")}).status_code == 400
    marks.write(str(recording / "session.mp4"), [36.0])
    data = client.get("/api/long_shorts/moments", params={"folder": str(recording), "file": "session.mp4", "length": 10, "threshold": 6}).json()
    assert data["marked"] == [28.0] and [m[0] for m in data["moments"]][1] == 28.0 and len(data["moments"]) == 3
    chapters = client.post("/api/video_editor/suggest_chapters", json={"folder": str(recording), "file": "session.mp4", "speed": "1"}).json()["chapters"]
    assert chapters[0] == {"start": 0.0, "kind": "start"} and any(c["kind"] == "moment" and 10 <= c["start"] <= 36 for c in chapters)


# --- דפדפן ---

@pytest.fixture
def moments_api(monkeypatch):
    from entrypoints.web.routes import moments, pro
    levels = {"a.mp4": _track(300, quiet=[(98, 100), (198, 200)], loud=[60, 210]), "b.mp4": _track(120)}
    monkeypatch.setattr(pro, "_source", lambda folder, file: str(file) if file in levels else None)
    monkeypatch.setattr(pro, "_cached", lambda kind, path, compute: {"cuts": []} if kind == "scenes" else {"levels": levels[path], "average": -20.0})
    monkeypatch.setattr(moments, "probe_video", lambda path: {"duration": len(levels[path]) / 10})
    monkeypatch.setattr(moments, "find_video_files", lambda folder: sorted(levels))
    monkeypatch.setattr(moments.marks, "read", lambda path: [])   # the real one asks ffprobe, and these files do not exist


def test_browser_picked_moments_reach_the_run_and_belong_to_their_folder(editor_page, moments_api, tmp_path):
    page = editor_page
    page.evaluate("(folder) => { state.folder = folder; _veEl('lsThreshold').value = '12'; _veEl('lsCount').value = '1'; openLsMoments(); }", str(tmp_path))
    page.wait_for_function("() => document.querySelectorAll('.moment-file').length === 2 && !/^מחפש/.test(document.getElementById('momentsStatus').textContent)")
    assert page.locator(".moment-row").count() == 2 and page.locator(".moment-pick:checked").count() == 1
    page.click("#momentsAll")
    page.fill(".moment-row:nth-of-type(1) .moment-start", "0:50")
    page.click("#momentsSave")
    picks = page.evaluate("() => _lsPicks()")
    assert list(picks) == ["a.mp4"] and picks["a.mp4"][0][:3] == [50, 69, 60] and len(picks["a.mp4"]) == 2
    assert page.evaluate("() => !document.getElementById('lsPicked').hidden")
    # פתיחה חוזרת זוכרת את הבחירה ואת התיקון
    page.evaluate("() => openLsMoments()")
    page.wait_for_function("() => document.querySelectorAll('.moment-pick:checked').length === 2")
    assert page.input_value(".moment-row:nth-of-type(1) .moment-start") == "0:50"
    page.keyboard.press("Escape")
    page.evaluate("() => { state.folder = 'C:\\\\other'; updateRunEnabled(); }")
    assert page.evaluate("() => _lsPicks()") is None and page.evaluate("() => document.getElementById('lsPicked').hidden")


def test_browser_a_marked_moment_is_picked_and_labelled(editor_page, moments_api, tmp_path, monkeypatch):
    from entrypoints.web.routes import moments
    monkeypatch.setattr(moments.marks, "read", lambda path: [150.0] if path == "a.mp4" else [])
    page = editor_page
    page.evaluate("(folder) => { state.folder = folder; _veEl('lsThreshold').value = '12'; _veEl('lsCount').value = '1'; openLsMoments(); }", str(tmp_path))
    page.wait_for_function("() => document.querySelectorAll('.moment-file').length === 2")
    assert page.locator(".moment-row").count() == 3 and page.locator(".moment-pick:checked").count() == 1
    assert page.locator(".moment-row:has(.moment-marked) .moment-pick").is_checked()
    assert page.locator(".moment-marked").bounding_box()["width"] > 60


def test_browser_a_moment_with_a_bad_time_is_not_saved(editor_page, moments_api, tmp_path):
    page = editor_page
    page.evaluate("(folder) => { state.folder = folder; _veEl('lsThreshold').value = '12'; openLsMoments(); }", str(tmp_path))
    page.wait_for_function("() => document.querySelectorAll('.moment-pick:checked').length === 2")
    page.fill(".moment-row:nth-of-type(1) .moment-end", "abc")
    page.click("#momentsSave")
    page.wait_for_selector(".moment-row.invalid")
    assert page.evaluate("() => _lsPicks()") is None


def test_browser_suggested_chapters_fill_the_field(editor_page, moments_api, tmp_path):
    page = editor_page
    page.evaluate("""(folder) => { state.folder = folder; const sel = _veEl('vePreviewFile');
                     sel.innerHTML = '<option value="a.mp4">a.mp4</option>'; sel.value = 'a.mp4';
                     return uiLoadLazy('moments').then(() => suggestVeChapters()); }""", str(tmp_path))
    lines = page.input_value("#veChapters").split("\n")
    assert lines[0] == "0:00 פתיחה" and "3:20 רגע חזק" in lines
