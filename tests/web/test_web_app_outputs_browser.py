# tests/web/test_web_app_outputs_browser.py
#
# 23.10.2026: מסך "תוצרים" בדפדפן - נטען כשפותחים אותו, מציג תוצרים מ-workspace זמני, מסנן לפי כלי ותאריך, "פתח
# בסטודיו" מכין תיקייה ופותח אותה (openProject), ו"פרסם" שולח את הנתיב ל-route של הפרסום. בלי העלאה אמיתית: fetch של
# /api/clips/* עטוף בדף (page.route לא תופס בקשות שה-service worker מטפל בהן).
import os
import subprocess
import time

import pytest

from tests.media_support import needs_ffmpeg
from utils.shared import export_dir
from utils.shared.ffmpeg_locator import get_ffmpeg_exe

pytestmark = [pytest.mark.filterwarnings("ignore::DeprecationWarning")]

CARDS = "() => document.querySelectorAll('#outputsList .output-card').length"
# textContent ולא inner_text: לכרטיס יש content-visibility:auto (19-access.css), ומיד אחרי הרינדור הדפדפן עוד לא החליט
# שהוא בתצוגה - innerText ריק (נכשל 3 מתוך 4 גם על master)
LIST_TEXT = "() => document.getElementById('outputsList').textContent"


def _video(path, days_old=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    stamp = time.time() - days_old * 86400
    os.utime(path, (stamp, stamp))
    return path


def test_the_outputs_screen_lists_filters_opens_and_publishes(editor_page, editor_server, tmp_path, monkeypatch):
    ws = tmp_path / "workspace"
    monkeypatch.setattr(editor_server["web_app"], "WORKSPACE_DIR", str(ws))
    monkeypatch.setattr(export_dir, "SETTINGS_PATH", str(tmp_path / "export_settings.json"))
    monkeypatch.delenv(export_dir.ENV_VAR, raising=False)
    _video(ws / "studio" / "horizontal" / "edited.mp4", days_old=40)
    lapse = _video(ws / "timelapses" / "vertical" / "lapse.mp4")
    page = editor_page
    assert not page.evaluate("() => !!(window.__uiLazyLoaded || {}).outputs")
    assert page.evaluate("() => document.querySelectorAll('template[data-lazy-html=\"outputs\"]').length") == 1
    page.evaluate("() => { closeVeEditor(); switchTab('outputs'); }")
    page.wait_for_function(CARDS + " === 2")
    assert page.evaluate("() => !!window.__uiLazyLoaded.outputs")
    assert page.evaluate("() => document.querySelectorAll('template[data-lazy-html=\"outputs\"]').length") == 0

    page.select_option("#outputsFilterDate", "1")
    page.wait_for_function(CARDS + " === 1")
    assert "lapse.mp4" in page.evaluate(LIST_TEXT)
    page.select_option("#outputsFilterDate", "")
    page.click("#outputsFilterTool [data-tool=studio]")
    page.wait_for_function(CARDS + " === 1")
    assert "edited.mp4" in page.evaluate(LIST_TEXT)
    assert page.eval_on_selector_all("#outputsFilterTool [aria-pressed=true]", "els => els.map(e => e.dataset.tool)") == ["studio"]
    assert page.locator("#outputsFilterTool button").count() == 3      # all, studio, timelapse: only tools that made something
    page.click("#outputsFilterTool [data-tool='']")
    page.fill("#outputsFilterName", "LAPSE")
    page.wait_for_function(CARDS + " === 1")

    page.evaluate("""() => {
      window.__opened = null;
      window.openProject = (folder) => { window.__opened = folder; };
      window.__posts = [];
      const realFetch = window.fetch;
      window.fetch = (url, options) => {
        if (/^\\/api\\/(clips\\/youtube_export|publish\\/(package|discord|suggest))/.test(String(url))) {
          window.__posts.push([String(url), JSON.parse(options.body)]);
          const body = {ok: true, configured: false, fallback_url: 'about:blank', upload_url: 'about:blank', caption: '', folder: 'x', channel_set: false,
                        title: 'מוצע', description: 'תיאור', tags: ['RL', 'goal'], source: 'ai'};
          return Promise.resolve(new Response(JSON.stringify(body), {status: 200}));
        }
        return realFetch(url, options);
      };
      window.open = () => null;
    }""")
    assert page.is_disabled("#outputsStudioBtn") and page.is_hidden("#outputsDetails")
    page.click("#outputsList .output-card")
    page.wait_for_function("() => !document.getElementById('outputsStudioBtn').disabled")
    page.click("#outputsStudioBtn")
    page.wait_for_function("() => !!window.__opened")
    assert page.evaluate("() => window.__opened") == str(ws / "timelapses" / "studio_handoff" / "vertical" / "lapse")

    # טופס הפרסום: אותו טקסט לכל פלטפורמה, והמונה מהשרת
    row = "#publishPlatforms [data-platform='tiktok']"
    page.wait_for_selector(row)
    page.fill("#publishTitle", "גול")
    page.fill("#publishDescription", "x" * 5000)
    page.wait_for_function(f"() => document.querySelector(\"{row} .hint\").classList.contains('over')")
    assert "5,005/4,000" in page.inner_text(row) and "יקוצר" in page.inner_text(row)
    assert "over" not in (page.get_attribute("#publishPlatforms [data-platform='twitch'] .hint", "class") or "")
    page.click("#publishSuggestBtn")
    page.wait_for_function("() => document.getElementById('publishTitle').value === 'מוצע'")
    assert page.input_value("#publishTags") == "RL, goal"
    for platform in ("tiktok", "discord", "youtube"):
        page.click(f"#publishPlatforms [data-platform='{platform}'] button")
    page.wait_for_function("() => window.__posts.length === 4")
    form = {"path": os.path.normpath(lapse), "title": "מוצע", "description": "תיאור", "tags": "RL, goal", "thumbnail_at": None}
    posts = dict(page.evaluate("() => window.__posts.slice(1)"))
    assert posts == {"/api/publish/package": {**form, "platform": "tiktok"}, "/api/publish/discord": form,
                     "/api/clips/youtube_export": {**form, "publish_at": ""}}


@needs_ffmpeg
def test_the_gallery_opens_the_form_on_its_clip_and_a_frame_becomes_the_thumbnail(editor_page, editor_server, tmp_path, monkeypatch):
    web_app = editor_server["web_app"]
    monkeypatch.setattr(web_app, "WORKSPACE_DIR", str(tmp_path / "workspace"))
    monkeypatch.setattr(web_app, "CLIPS_DIR", str(tmp_path / "workspace" / "clips"))
    clip = tmp_path / "workspace" / "clips" / "goal.mp4"
    clip.parent.mkdir(parents=True)
    subprocess.run([get_ffmpeg_exe(), "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=180x320:r=10:d=2", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(clip)], check=True, timeout=60)
    page = editor_page
    page.evaluate("() => { closeVeEditor(); switchTab('gallery'); }")
    page.click("#galleryList .gallery-card")
    page.click("#galleryPublishBtn")
    page.wait_for_selector("#publishPlatforms [data-platform='shorts']")          # אנכי וקצר
    assert "goal.mp4" in page.inner_text("#outputsName")
    page.wait_for_function("() => document.getElementById('outputsPreview').readyState >= 2")
    page.evaluate("() => { document.getElementById('outputsPreview').currentTime = 1; }")
    page.wait_for_function("() => { const v = document.getElementById('outputsPreview'); return !v.seeking && v.currentTime === 1; }")
    page.click("#publishFrameBtn")
    assert page.evaluate("() => [_publishDraft().thumbnail_at, document.getElementById('publishThumb').height]") == [1, 96]
    page.click("#publishFrameClear")
    assert page.is_hidden("#publishThumb") and page.evaluate("() => _publishDraft().thumbnail_at") is None


@needs_ffmpeg
def test_cards_show_the_length_and_the_panel_closes_back_to_the_card(editor_page, editor_server, tmp_path, monkeypatch):
    ws = tmp_path / "workspace"
    monkeypatch.setattr(editor_server["web_app"], "WORKSPACE_DIR", str(ws))
    monkeypatch.setattr(export_dir, "SETTINGS_PATH", str(tmp_path / "export_settings.json"))
    monkeypatch.delenv(export_dir.ENV_VAR, raising=False)
    video = ws / "studio" / "vertical" / "goal.mp4"
    video.parent.mkdir(parents=True)
    subprocess.run([get_ffmpeg_exe(), "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=180x320:r=10:d=3", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", str(video)], check=True, timeout=60)
    _video(ws / "studio" / "vertical" / "broken.mp4", days_old=2)
    page = editor_page
    page.evaluate("() => { closeVeEditor(); switchTab('outputs'); }")
    page.wait_for_function("() => [...document.querySelectorAll('.output-time')].map(e => e.textContent).join() === '0:03,'")
    page.click("#outputsList .output-card >> nth=0")
    page.wait_for_selector("#outputsDetails")
    page.set_viewport_size({"width": 390, "height": 800})              # narrow: the panel replaces the grid
    assert page.is_hidden("#outputsList") and page.is_visible("#publishTitle")
    page.focus("#publishTitle")
    page.keyboard.press("Escape")
    assert page.is_hidden("#outputsDetails") and page.is_visible("#outputsList")
    assert page.evaluate("() => document.activeElement.dataset.path").endswith("goal.mp4")
    assert page.is_disabled("#outputsStudioBtn")


def test_a_clip_that_is_being_sent_to_discord_is_not_reported_as_stuck(editor_page):
    editor_page.evaluate("() => { closeVeEditor(); switchTab('outputs'); }")
    editor_page.wait_for_function("() => typeof _watchDiscordSend === 'function'")      # המסך נטען רק כשפותחים אותו
    said = editor_page.evaluate("""async () => {
      const said = [], realFetch = window.fetch, realTimeout = window.setTimeout, realToast = window.uiToast;
      window.uiToast = (text) => said.push(text);
      window.setTimeout = (fn, ms) => realTimeout(fn, ms === 5000 ? 0 : ms);
      const run = async (statuses) => {
        said.length = 0;
        window.fetch = async () => new Response(JSON.stringify({row: {status: statuses.length > 1 ? statuses.shift() : statuses[0]}}));
        _watchDiscordSend(1, 0);
        while (!said.length) await new Promise((r) => realTimeout(r, 5));
        return said[0];
      };
      try {
        return [await run([...Array(20).fill("sending"), "sent"]), await run(["pending"])];
      } finally {
        window.fetch = realFetch; window.setTimeout = realTimeout; window.uiToast = realToast;
      }
    }""")
    assert "נשלח לדיסקורד" in said[0] and "ודא שהבוט" in said[1]
