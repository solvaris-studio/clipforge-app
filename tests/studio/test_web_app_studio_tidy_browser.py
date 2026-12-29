# tests/studio/test_web_app_studio_tidy_browser.py
#
# 29.12.2026 (2.5): הסטודיו המסודר - שום דבר לא נחתך, שדה אחד עם הסבר אחד, ומה שנדיר מקופל.
import pytest

pytestmark = pytest.mark.browser

_FAKE = """() => {
  const files = ['a very long recording name 2026-12-29 18-30-55 ranked match.mp4', 'b.mp4', 'c.mp4'];
  state.folder = 'C:/clips';
  _veQueueState = files.map((name) => ({name, selected: true}));
  for (const name of files) _veQueueMeta['C:/clips|' + name] = {duration: 75, width: 1920, height: 1080, fps: '60/1', size: 5e6, has_audio: true};
  openStudio();
  _renderVeQueue();
}"""


def _open(page, width=1440, height=900):
    page.set_viewport_size({"width": width, "height": height})
    page.evaluate(_FAKE)
    page.wait_for_function("() => typeof _veTimelineDocked === 'function'", timeout=20000)     # 89-studio-more.js


def test_the_extras_load_also_when_the_script_is_chosen_directly(editor_page):
    """selectScript מדליק את הסטודיו לבד, ואז setVeFocus (שטען את התוספות) לא נקרא."""
    page = editor_page
    page.evaluate("() => closeVeEditor()")
    page.evaluate("() => openStudio()")
    page.wait_for_function("() => typeof _veTimelineDocked === 'function'", timeout=20000)


@pytest.mark.parametrize("size", [(1366, 768), (1440, 900), (1920, 1080)])
def test_file_names_are_whole_and_the_columns_do_not_overflow(editor_page, size):
    page = editor_page
    _open(page, *size)
    page.evaluate("() => { if (document.getElementById('videoEditorOptions').classList.contains('ve-queue-rail')) toggleVeRail('queue'); }") \
        if size[0] < 1440 and page.evaluate("() => typeof toggleVeRail === 'function'") else None
    cut = page.evaluate("""() => [...document.querySelectorAll('.ve-queue-name, .ve-queue-meta')]
        .filter((el) => el.offsetParent && el.scrollWidth > el.clientWidth + 1).map((el) => el.textContent)""")
    assert cut == []
    wide = page.evaluate("""() => ['veViewer', 'veCategories'].map((id) => document.getElementById(id))
        .filter((el) => el.scrollWidth > el.clientWidth + 1).map((el) => el.id)""")
    assert wide == []


def test_every_setting_has_one_help_button(editor_page):
    page = editor_page
    _open(page)
    assert page.evaluate("""() => [...document.querySelectorAll('#veCategories .ve-row')]
        .filter((row) => row.querySelectorAll(':scope .ve-help-toggle').length > 1).length""") == 0


def test_rare_queue_options_are_folded_under_the_files(editor_page):
    page = editor_page
    _open(page)
    assert page.locator("#veQueueOptions").evaluate("el => el.open") is False
    assert not page.is_visible("#veQueueSort")
    page.evaluate("() => { const cat = document.querySelector('#videoEditorOptions details[data-cat=\"queue\"]'); cat.open = true; }")
    page.click("#veQueueOptions > summary")
    assert page.is_visible("#veQueueSort") and page.is_visible("#veConcatMode")


def test_the_run_button_says_how_many_clips(editor_page):
    page = editor_page
    _open(page)
    assert "3 קליפים" in page.inner_text("#veStickyRunBtn")
    page.evaluate("() => { _veQueueState[1].selected = _veQueueState[2].selected = false; _renderVeQueue(); }")
    assert "קליפ אחד" in page.inner_text("#veStickyRunBtn")


def test_undo_is_in_the_top_bar(editor_page):
    page = editor_page
    _open(page)
    page.evaluate("() => _veResetUndoHistory()")
    assert page.is_disabled("#veUndoBtn")
    page.evaluate("() => { const el = document.getElementById('veSpeed'); el.value = '1.5'; el.dispatchEvent(new Event('input', {bubbles: true})); el.dispatchEvent(new Event('change', {bubbles: true})); }")
    page.wait_for_function("() => !document.getElementById('veUndoBtn').disabled")
    before = page.evaluate("() => document.getElementById('veSpeed').value")
    page.click("#veUndoBtn")
    assert page.evaluate("() => document.getElementById('veSpeed').value") != before and page.is_disabled("#veUndoBtn")


def test_the_studio_is_visible_on_a_phone(editor_page):
    """הסטודיו קיבל את העמודה הראשונה של "0 1fr" גם כשיש עמודה אחת, ונשאר מסך שחור."""
    page = editor_page
    _open(page, 390, 844)
    box = page.locator("#videoEditorOptions").bounding_box()
    assert box["width"] >= 340
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 390
