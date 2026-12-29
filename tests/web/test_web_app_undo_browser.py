# tests/web/test_web_app_undo_browser.py
#
# 29.12.2026 (2.5): אחרי מחיקה או איפוס יש "החזר" בהודעה עצמה, והוא מחזיר בדיוק את מה שהיה.
import json

import pytest

pytestmark = pytest.mark.browser

YES = "() => { veConfirm = async () => true; }"
RESTORED = "() => [...document.querySelectorAll('.toast-msg')].some((el) => el.textContent.includes('הוחזר'))"


def _undo(page):
    page.click(".toast-action")
    page.wait_for_function(RESTORED)


def test_resetting_the_studio_can_be_undone(editor_page):
    page = editor_page
    page.evaluate(YES)
    page.evaluate("() => { document.getElementById('veSpeed').value = '1.5'; document.getElementById('veEqContrast').value = '1.3'; }")
    before = page.evaluate("() => JSON.stringify(_collectRunOptions())")
    page.evaluate("() => resetVideoEditorToDefaults()")
    page.wait_for_function("(before) => JSON.stringify(_collectRunOptions()) !== before", arg=before)
    _undo(page)
    after = json.loads(page.evaluate("() => JSON.stringify(_collectRunOptions())"))
    before = json.loads(before)
    before.pop("favorite_fields"), after.pop("favorite_fields")        # "בשימוש לאחרונה" - לא הגדרה של הסרטון
    assert after == before and after["speed"] == 1.5


def test_a_deleted_style_comes_back(editor_page):
    page = editor_page
    page.evaluate(YES)
    page.evaluate("""async () => { await uiSendJson('/api/video_editor_profiles', {name: 'undo me', settings: {speed: 1.25}});
      await loadVideoEditorProfiles(); document.getElementById('vePreset').value = 'profile:undo me'; }""")
    page.evaluate("() => deleteVideoEditorProfile()")
    page.wait_for_function("() => !state.videoEditorProfiles['undo me']")
    _undo(page)
    assert page.evaluate("() => state.videoEditorProfiles['undo me'].speed") == 1.25


def test_a_deleted_project_comes_back(editor_page, tmp_path):
    page = editor_page
    page.evaluate("""async (folder) => { await uiSendJson('/api/editor_projects', {folder, name: 'My project', targets: ['tiktok']}, 'PUT');
      await deleteVeProject({folder, name: 'My project'}); }""", str(tmp_path))
    get = "async (f) => (await (await fetch('/api/editor_projects/by_folder?folder=' + encodeURIComponent(f))).json()).project"
    assert page.evaluate(get, str(tmp_path)) is None
    _undo(page)
    assert page.evaluate(get, str(tmp_path))["name"] == "My project"


def test_reset_of_all_settings_can_be_undone(editor_page):
    page = editor_page
    page.evaluate("() => uiLoadLazy('settings')")
    page.evaluate(YES)
    page.evaluate("async () => uiSendJson('/api/settings/import', {language: 'he', output_dir: 'C:/my clips'})")
    page.evaluate("() => resetAllSettings()")
    page.wait_for_selector(".toast-action")
    export = "async () => (await (await fetch('/api/settings/export')).json()).output_dir"
    assert page.evaluate(export) != "C:/my clips"
    _undo(page)
    assert page.evaluate(export) == "C:/my clips"


def test_a_failed_undo_says_so(editor_page):
    page = editor_page
    page.evaluate("() => { uiUndoToast('x', async () => { throw new Error('disk full'); }); }")
    page.click(".toast-action")
    page.wait_for_function("() => [...document.querySelectorAll('.toast[data-tone=\"bad\"]')].some((el) => el.textContent.includes('disk full'))")


def test_opening_the_settings_keeps_the_interface_colour(editor_page):
    """הכניסה למסך ההגדרות החליפה את צבע הממשק לצבע של אפליקציית שולחן העבודה (ירוק), בלי שנבחר דבר."""
    page = editor_page
    brand = "() => getComputedStyle(document.documentElement).getPropertyValue('--brand')"
    before = page.evaluate(brand)
    page.evaluate("() => switchTab('globalsettings')")
    page.wait_for_function("() => document.querySelectorAll('#themeSwatches button').length > 2")
    assert page.evaluate(brand) == before
    page.evaluate("async () => { _selectedThemeName = 'Pink'; await saveStyleSettings(); }")
    assert page.evaluate(brand) != before
