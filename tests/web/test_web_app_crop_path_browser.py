# tests/web/test_web_app_crop_path_browser.py
#
# 28.12.2026 (2.5): "עוקב אחרי הפעולה" בסטודיו, ותיקון המסלול לקליפ אחד בחלון משלו.
import subprocess

import pytest

from tests.media_support import needs_ffmpeg
from utils.shared.ffmpeg_locator import get_ffmpeg_exe

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def _open(page, folder):
    subprocess.run([get_ffmpeg_exe(), "-y", "-v", "error", "-f", "lavfi", "-i", "color=0x203040:s=320x180:r=15:d=6", "-c:v", "libvpx", "-b:v", "200k",
                    str(folder / "a.webm")], check=True)                  # webm: לדפדפן של הטסטים אין H.264
    page.evaluate("(f) => { document.getElementById('folderInput').value = f; onFolderTyped(); }", str(folder))
    page.wait_for_function("() => [...document.getElementById('vePreviewFile').options].some(o => o.value === 'a.webm')")
    page.evaluate("() => { document.getElementById('vePreviewFile').value = 'a.webm'; }")


def _choose(page, element_id, value):
    page.evaluate("([id, v]) => { const el = document.getElementById(id); el.value = v; el.dispatchEvent(new Event('change', {bubbles: true})); }", [element_id, value])


def test_following_the_action_is_one_choice_in_the_fill_list(editor_page):
    page = editor_page
    page.evaluate("() => document.querySelector('#veFormatChips button[data-format=\"9:16\"]').click()")
    _choose(page, "veFillMode", "follow_face")
    opts = page.evaluate("() => _collectRunOptions()")
    assert opts["smart_crop"] and opts["smart_crop_follow"] and opts["smart_crop_face"]
    assert not page.evaluate("() => document.getElementById('veCropPathRow').hidden")
    _choose(page, "veFillMode", "smart")
    opts = page.evaluate("() => _collectRunOptions()")
    assert opts["smart_crop"] and not opts["smart_crop_follow"] and not opts["smart_crop_face"]
    assert page.evaluate("() => document.getElementById('veCropPathRow').hidden")


@needs_ffmpeg
def test_a_path_is_fixed_by_dragging_and_kept_for_one_clip(editor_page, tmp_path, monkeypatch):
    from utils.media import follow_crop
    monkeypatch.setattr(follow_crop, "track", lambda *a, **k: [(0.0, 0.3), (2.0, 0.3), (3.0, 0.7), (6.0, 0.7)])
    page = editor_page
    _open(page, tmp_path)
    page.evaluate("() => document.querySelector('#veFormatChips button[data-format=\"9:16\"]').click()")
    _choose(page, "veFillMode", "follow")
    page.evaluate("() => openVeCropPath()")
    page.wait_for_selector("#cropPathFrame:not([hidden])")
    assert page.is_disabled("#cropPathReset")
    # שורת הכפתורים של חלון יושבת בתחתית שלו ולא מכסה את התוכן שמעליה
    assert page.evaluate("""() => document.querySelector('.crop-path-modal .actions').getBoundingClientRect().top
        >= document.getElementById('cropPathBody').getBoundingClientRect().bottom""")
    frame, video = page.locator("#cropPathFrame").bounding_box(), page.locator("#cropPathVideo").bounding_box()
    assert abs((frame["x"] + frame["width"] / 2 - video["x"]) / video["width"] - 0.3) < 0.01
    assert abs(frame["width"] / video["width"] - 9 / 16 * 180 / 320) < 0.01
    x, y = frame["x"] + frame["width"] / 2, frame["y"] + frame["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + video["width"] * 0.2, y, steps=4)
    page.mouse.up()
    page.click("#cropPathSave")
    path = page.evaluate("() => _collectRunOptions()")["clip_edits"]["a.webm"]["crop_path"]
    assert [t for t, _ in path] == [0, 2, 3, 6]                                   # כל הקטע שעומד זז, והסוף לא
    assert [round(value, 1) for _, value in path] == [0.5, 0.5, 0.7, 0.7]
    # פתיחה חוזרת מציגה את התיקון, ו"חזרה לאוטומטי" מוחקת אותו
    page.evaluate("() => openVeCropPath()")
    page.wait_for_selector("#cropPathReset:not([disabled])")
    page.click("#cropPathReset")
    page.click("#cropPathSave")
    assert "a.webm" not in page.evaluate("() => _collectRunOptions()").get("clip_edits", {})


@needs_ffmpeg
def test_splitting_lets_one_part_move_alone(editor_page, tmp_path, monkeypatch):
    from utils.media import follow_crop
    monkeypatch.setattr(follow_crop, "track", lambda *a, **k: [(0.0, 0.5), (6.0, 0.5)])
    page = editor_page
    _open(page, tmp_path)
    page.evaluate("() => document.querySelector('#veFormatChips button[data-format=\"9:16\"]').click()")
    _choose(page, "veFillMode", "follow")
    page.evaluate("() => openVeCropPath()")
    page.wait_for_selector("#cropPathFrame:not([hidden])")
    page.evaluate("() => { document.getElementById('cropPathVideo').currentTime = 3; }")
    page.wait_for_function("() => { const v = document.getElementById('cropPathVideo'); return !v.seeking && v.currentTime === 3; }")
    page.click("#cropPathSplit")
    page.evaluate("() => _cropMoveTo(4, 0.8)")
    assert page.evaluate("() => [_cropPosition(1), _cropPosition(2.9), _cropPosition(3.2), _cropPosition(6)]") == [0.5, 0.5, 0.8, 0.8]
