# tests/web/test_web_app_home_browser.py
#
# 29.12.2026 (2.5): the grouped navigation, the home screen and the first-run setup, in a real browser.
import json

import pytest

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")

READY = "() => typeof state !== 'undefined' && state.scripts && state.scripts.length > 0"


@pytest.fixture
def open_page(editor_server, edge_browser):
    """Opens the app on the home screen. `fake` maps an API path to the JSON it returns (GET only)."""
    contexts = []

    def _open(fake=None, width=1440, height=900, lang="he"):
        context = edge_browser.new_context(viewport={"width": width, "height": height}, locale="he-IL", service_workers="block")
        contexts.append(context)
        context.add_init_script(f"localStorage.setItem('uiLang', '{lang}'); localStorage.setItem('uiTourSeen', '1');")
        context.add_init_script("""(() => { const fake = %s, real = window.fetch;
          window.fetch = (input, init) => { const path = new URL(typeof input === 'string' ? input : input.url, location.href).pathname;
            return path in fake && !(init && init.method) ? Promise.resolve(new Response(JSON.stringify(fake[path]))) : real(input, init); }; })()""" % json.dumps(fake or {}))
        page = context.new_page()
        page.goto(f"{editor_server['base_url']}/?token={editor_server['web_app'].ACCESS_TOKEN}")
        page.wait_for_function(READY, timeout=20000)
        page.wait_for_selector("#homePanel .home-action")
        return page

    yield _open
    for context in contexts:
        context.close()


def test_the_navigation_is_grouped_and_names_the_open_screen(open_page):
    page = open_page()
    groups = page.eval_on_selector_all(".rail-group", "els => els.map(g => [g.querySelector('.rail-title').textContent, g.querySelectorAll('.tab-btn').length])")
    assert groups == [["יצירה", 4], ["ספרייה", 3], ["אוטומציה", 4]]
    assert page.inner_text("#screenTitle") == "בית"
    for tab, title in (("recording", "הקלטה"), ("gallery", "גלריה ואישורים"), ("globalsettings", "הגדרות")):
        page.click(f'.nav-rail .tab-btn[data-tab="{tab}"]')
        assert page.inner_text("#screenTitle") == title
        assert page.locator(".nav-rail :is(.active, .rail-active)").count() == 1
    page.click(".nav-rail .rail-home")
    assert page.is_visible("#homePanel") and page.inner_text("#screenTitle") == "בית"


def test_gallery_and_approvals_share_one_entry(open_page):
    page = open_page({"/api/approvals": [{"id": 1, "path": "a.mp4", "name": "a.mp4", "game": "G", "created_at": "2026-12-01"}]})
    page.wait_for_function("() => document.getElementById('approvalsBadge').textContent === '1' && !document.getElementById('approvalsBadge').hidden")
    page.click('.nav-rail .tab-btn[data-tab="gallery"]')
    page.click('[data-tab-panel="gallery"] .sub-tabs [data-tab="approvals"]')
    assert page.is_visible('[data-tab-panel="approvals"]')
    assert page.evaluate("() => document.querySelector('.nav-rail [data-tab=gallery]').classList.contains('active')")
    # both are still reachable by name, and the count is not part of the name
    page.keyboard.press("Control+k")
    page.fill("#paletteInput", "אישור")
    labels = page.eval_on_selector_all("#paletteList > div:not(.ve-palette-section)", "els => els.map(e => e.textContent.trim())")
    assert any(label.endswith("אישור קליפים") for label in labels) and any(label.endswith("גלריה ואישורים") for label in labels)


def test_home_shows_what_waits_for_the_user_and_what_runs(open_page):
    page = open_page({"/api/approvals": [{"id": i, "path": "a.mp4", "name": "a.mp4", "game": "G", "created_at": "2026-12-01"} for i in range(3)],
                      "/api/dataviz/packages": [{"status": "pending"}, {"status": "approved"}],
                      "/api/backup/daily": {"enabled": True, "last_ok": "2026-12-01T10:00:00", "last_error": None, "same_drive": True}})
    page.wait_for_function("() => document.querySelectorAll('.home-wait').length === 3")
    assert page.eval_on_selector_all(".home-wait b", "els => els.map(e => e.textContent)") == [
        "3 קליפים לאישור", "סרטון נתונים אחד לפרסום", "הגיבוי נשמר על אותו כונן של הנתונים"]
    page.evaluate("""() => { uiMarkRunOwner('studio', '🎬 סטודיו');
      document.dispatchEvent(new CustomEvent('cf-progress', {detail: {pct: 38}})); }""")
    assert page.evaluate("() => document.querySelector('#homeNow progress').value") == 38
    assert "38%" in page.inner_text("#homeNow")
    page.evaluate("() => document.dispatchEvent(new CustomEvent('cf-finished', {detail: {}}))")
    assert page.locator("#homeNow progress").count() == 0
    page.click(".home-wait >> nth=0 >> button")
    assert page.is_visible('[data-tab-panel="approvals"]')


def test_nothing_waiting_hides_the_card(open_page):
    page = open_page({"/api/approvals": [], "/api/dataviz/packages": [], "/api/backup/daily": {"enabled": True, "last_ok": None, "last_error": None, "same_drive": True}})
    page.wait_for_function("() => document.querySelector('#homeProjects').children.length > 0")
    page.wait_for_function("() => typeof uiPendingWork !== 'function' || uiPendingWork() === 0")
    assert not page.is_visible("#homeWaiting")


def test_shorts_action_opens_the_shorts_screen_and_the_publishing_settings_stay_next_to_it(open_page):
    page = open_page()
    page.click(".home-action >> text=להכין Shorts")
    page.wait_for_selector("#shStep1")
    assert page.inner_text("#screenTitle") == "Shorts" and page.locator('[data-tab-panel="shorts"] .sub-tabs .active').count() == 1
    page.click('[data-tab-panel="shorts"] .sub-tabs [data-tab="rocket"]')
    assert page.is_visible("#rsPreset") and page.evaluate("() => document.querySelector('.nav-rail [data-tab=shorts]').classList.contains('active')")


def test_first_run_goes_from_language_to_a_ready_studio(open_page, tmp_path):
    clips = tmp_path / "Captures"
    clips.mkdir()
    page = open_page({"/api/recording/import/sources": {"sources": [
        {"id": "nvidia", "label": "NVIDIA ShadowPlay", "path": str(clips), "new": 24}, {"id": "steam", "label": "Steam", "path": "X:/none", "new": 0}]}})
    page.evaluate("() => startFirstRun()")
    page.wait_for_selector("#firstRunLanguages button")
    assert page.locator("#firstRunLanguages button").count() == page.evaluate("() => UI_LANGUAGES.length")
    page.click("#firstRunNext")
    page.wait_for_selector("#firstRunFolders button >> text=NVIDIA ShadowPlay")
    assert "24" in page.inner_text("#firstRunFolders") and "Steam" not in page.inner_text("#firstRunFolders")
    assert page.is_disabled("#firstRunNext")                   # a folder is needed
    page.click("#firstRunFolders button >> nth=0")
    page.click("#firstRunNext")
    page.wait_for_selector("#firstRunTargets button")
    page.click("#firstRunTargets button >> text=TikTok")
    page.click("#firstRunNext")
    page.wait_for_function("() => document.body.classList.contains('ve-focus')")
    assert page.evaluate("() => state.folder") == str(clips)
    assert page.evaluate("() => _veTargets()") == ["youtube", "tiktok"]
    assert page.evaluate("() => localStorage.getItem('uiTourSeen')") == "1"


def test_the_more_menu_opens_a_dialog_and_gives_the_focus_back(open_page):
    page = open_page()
    page.wait_for_function("() => typeof uiPendingWork === 'function' && uiPendingWork() === 0")
    page.click("#topMoreBtn")
    page.click("#topMoreMenu #settingsBtn")
    page.wait_for_function("() => document.getElementById('settingsModalBg').classList.contains('show')")
    assert not page.is_visible("#topMoreMenu")
    page.wait_for_function("() => document.getElementById('settingsModalBg').contains(document.activeElement)")
    page.keyboard.press("Escape")
    page.wait_for_function("() => document.activeElement && document.activeElement.id === 'topMoreBtn'")


@pytest.mark.parametrize("width,height", [(1440, 900), (1000, 700), (390, 844)])
@pytest.mark.parametrize("lang", ["he", "en"])
def test_the_shell_fits_the_window(open_page, width, height, lang):
    page = open_page(width=width, height=height, lang=lang)
    page.wait_for_function("() => document.documentElement.classList.contains('ui-lang-ready')")
    assert page.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
    cut = page.evaluate("""() => [...document.querySelectorAll('.nav-rail .tab-btn, .home-action, .home-card-head')]
      .filter(e => e.offsetParent && e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.trim())""")
    assert cut == []
