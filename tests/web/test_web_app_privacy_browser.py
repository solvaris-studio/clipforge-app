# tests/web/test_web_app_privacy_browser.py
#
# 28.12.2026 (2.5): "טשטוש פרטיות" בסטודיו: סימון אזור בגרירה, אזורים לקליפ אחד, והשאלה לפני ריצה עם פנים שלא נבדקו.
import pytest

from tests.web.test_web_app_crop_path_browser import _open
from tests.media_support import needs_ffmpeg
from utils.media import privacy_blur

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


@pytest.fixture
def studio(editor_page, tmp_path, monkeypatch):
    monkeypatch.setattr(privacy_blur, "face_tracks", lambda *a, **k: [[(0.0, (0.7, 0.2, 0.1, 0.2)), (6.0, (0.7, 0.2, 0.1, 0.2))]])
    _open(editor_page, tmp_path)
    return editor_page


def _draw(page, x0, y0, x1, y1):
    page.wait_for_function("() => document.getElementById('privacyVideo').readyState >= 1")
    box = page.locator("#privacyBoxes").bounding_box()
    page.mouse.move(box["x"] + x0 * box["width"], box["y"] + y0 * box["height"])
    page.mouse.down()
    page.mouse.move(box["x"] + x1 * box["width"], box["y"] + y1 * box["height"], steps=4)
    page.mouse.up()


def _regions(page):
    return page.evaluate("() => _veParseRangesText(_collectRunOptions().blur_regions)")


@needs_ffmpeg
def test_an_area_is_drawn_timed_and_saved(studio):
    page = studio
    page.evaluate("() => openVePrivacy()")
    page.wait_for_selector("#privacyModalBg.show")
    _draw(page, 0.1, 0.5, 0.4, 0.9)
    page.fill("#privacyList .privacy-time >> nth=0", "0:01")
    page.fill("#privacyList .privacy-time >> nth=1", "0:03")
    page.locator("#privacyList .privacy-time >> nth=1").press("Tab")
    page.click("#privacySave")
    region, = _regions(page)
    assert [round(region[key], 1) for key in ("x", "y", "w", "h", "start", "end")] == [0.1, 0.5, 0.3, 0.4, 1, 3]
    assert not page.evaluate("() => document.querySelector('[data-card=\"privacy\"]').hidden")


@needs_ffmpeg
def test_one_clip_can_have_no_areas(studio):
    page = studio
    page.evaluate("() => _veSetFieldValue(_veEl('veBlurRegions'), JSON.stringify([{x: 0, y: 0, w: 0.5, h: 0.5}]))")
    page.evaluate("() => { enterVeClipMode('a.webm'); openVePrivacy(); }")
    page.wait_for_selector("#privacyList .privacy-row")
    page.click("#privacyList .privacy-row button:last-child")
    page.click("#privacySave")
    options = page.evaluate("() => { exitVeClipMode(); return _collectRunOptions(); }")
    assert options["clip_edits"]["a.webm"]["blur_regions"] == [] and "0.5" in options["blur_regions"]


@needs_ffmpeg
def test_a_run_with_unchecked_faces_asks_first(studio):
    page = studio
    page.evaluate("() => { const el = document.getElementById('veBlurFaces'); el.checked = true; el.dispatchEvent(new Event('change', {bubbles: true})); }")
    page.evaluate("() => { window._gate = undefined; vePrivacyGate(_collectRunOptions()).then(go => { window._gate = go; }); }")
    page.wait_for_selector("#veConfirmModalBg.show")
    page.click("#veConfirmCancelBtn")                                             # "בדוק קודם" פותח את החלון
    page.wait_for_selector("#privacyBoxes .privacy-face")
    page.click("#privacySave:not([disabled])")
    assert page.evaluate("() => window._gate") is False
    assert page.evaluate("() => vePrivacyGate(_collectRunOptions())") is True     # נבדק: בלי שאלה
