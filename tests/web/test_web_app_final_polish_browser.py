# tests/web/test_web_app_final_polish_browser.py
#
# 29.12.2026: הגלריה בבקשה אחת, החלפת שפה בזמן החלפה, וטופס הפרסום והסרגל בטלפון.
import json
from contextlib import contextmanager

import pytest

pytestmark = [pytest.mark.filterwarnings("ignore::DeprecationWarning")]
CLIPS = 240   # הדפדפן טוען מראש גם תמונות שקצת מתחת לקצה המסך


@contextmanager
def _fetches(page):
    page.evaluate("""() => { window.__urls = []; window.__fetch = window.fetch;
      window.fetch = (url, opts) => { window.__urls.push(String(url)); return window.__fetch(url, opts); }; }""")
    try:
        yield lambda: page.evaluate("() => window.__urls")
    finally:
        page.evaluate("() => { window.fetch = window.__fetch; }")


def test_the_gallery_needs_one_request_and_only_visible_pictures(editor_page, editor_server, tmp_path, monkeypatch):
    from utils.media.clip_tagger import tags_cache_path
    web_app = editor_server["web_app"]
    clips, tags = tmp_path / "clips", tmp_path / "tags"
    clips.mkdir()
    tags.mkdir()
    for i in range(CLIPS):
        (clips / f"clip{i:03}.mp4").write_bytes(b"x")
    with open(tags_cache_path(str(clips / "clip007.mp4"), str(tags)), "w", encoding="utf-8") as f:
        json.dump({"tags": ["epic"]}, f)
    monkeypatch.setattr(web_app, "CLIPS_DIR", str(clips))
    monkeypatch.setattr(web_app, "TAGS_CACHE_DIR", str(tags))
    page = editor_page
    page.evaluate("() => closeVeEditor()")
    asked = []
    page.on("request", lambda request: asked.append(request.url) if "/api/clips/thumbnail" in request.url else None)
    with _fetches(page) as urls:
        page.evaluate("() => { switchTab('gallery'); loadGallery(); loadGallery(); }")   # כניסות מהירות זו אחרי זו
        page.wait_for_function(f"() => document.querySelectorAll('.gallery-card').length === {CLIPS}")
        page.wait_for_function("() => document.querySelector('#galleryList').textContent.includes('epic')")
        per_clip = [url for url in urls() if "/api/clips/tags" in url or "/api/clips/friend_tags" in url]
    assert per_clip == []
    assert len(set(asked)) < CLIPS / 2
    page.evaluate("""() => { const s = document.getElementById('galleryFilterTag'); if (![...s.options].some(o => o.value === 'epic')) s.add(new Option('epic', 'epic'));
      s.value = 'epic'; filterGallery(); }""")
    assert page.evaluate("() => [...document.querySelectorAll('.gallery-card')].filter(c => c.offsetParent).length") == 1


def test_two_language_changes_at_once_end_in_the_last_one(editor_page):
    page = editor_page
    try:
        page.evaluate("() => Promise.all([setUiLanguage('en'), setUiLanguage('de'), setUiLanguage('he')])")
        state = page.evaluate("() => [document.documentElement.lang, document.documentElement.dir, localStorage.getItem('uiLang'), document.getElementById('paletteBtn').textContent]")
        assert state[:3] == ["he", "rtl", "he"] and "חיפוש" in state[3]
        page.evaluate("() => Promise.all([setUiLanguage('he'), setUiLanguage('en')])")
        state = page.evaluate("() => [document.documentElement.lang, document.documentElement.dir, localStorage.getItem('uiLang'), document.getElementById('paletteBtn').textContent]")
        assert state[:3] == ["en", "ltr", "en"] and "חיפוש" not in state[3]
    finally:
        page.evaluate("() => setUiLanguage('he')")


def test_a_choice_made_during_start_up_is_kept(editor_page):
    page = editor_page
    try:
        lang = page.evaluate("""async () => {
          const real = window.fetch; let answer;
          localStorage.removeItem('uiLang'); _uiLangChosen = false;
          window.fetch = (url, opts) => String(url).includes('/api/settings/style') ? new Promise((ok) => { answer = ok; }) : real(url, opts);
          try {
            _uiInitPrefs();
            const chosen = setUiLanguage('he');
            answer(new Response('{"language": "en"}'));
            await chosen; await new Promise((ok) => setTimeout(ok, 0)); await _uiLangTurn;
          } finally { window.fetch = real; }
          return [document.documentElement.lang, localStorage.getItem('uiLang')];
        }""")
        assert lang == ["he", "he"]
    finally:
        page.evaluate("() => setUiLanguage('he')")


def test_the_publishing_form_waits_for_a_video(editor_page):
    page = editor_page
    page.evaluate("() => { closeVeEditor(); switchTab('outputs'); }")
    page.wait_for_selector("#outputsStatus", state="visible")
    if page.evaluate("() => _selectedOutput === null"):
        assert not page.is_visible("#publishTitle")


def test_on_a_phone_the_active_screen_is_visible_in_the_bottom_bar(editor_page):
    page = editor_page
    before = page.viewport_size
    page.set_viewport_size({"width": 390, "height": 844})
    try:
        page.evaluate("() => closeVeEditor()")
        for tab in ("globalsettings", "scripts", "gallery"):
            page.evaluate("(tab) => switchTab(tab)", tab)
            box = page.evaluate("""() => { const a = document.querySelector('.nav-rail :is(.tab-btn.active, .tab-btn.rail-active)').getBoundingClientRect();
              const b = document.querySelector('.nav-rail').getBoundingClientRect(); return [a.left - b.left, b.right - a.right]; }""")
            assert min(box) >= -1, (tab, box)
        assert not page.is_visible(".topbar-search .kbd-combo")
    finally:
        page.set_viewport_size(before)
