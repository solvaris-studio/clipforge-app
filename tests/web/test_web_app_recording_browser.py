# tests/web/test_web_app_recording_browser.py
#
# 16.11.2026 (2.0): מסך "🔴 הקלטה" בדפדפן. הנתונים מזויפים בדף (fetch עטוף - page.route לא תופס בקשות שה-service worker
# מטפל בהן), וכל POST נרשם במקום לרוץ: שום הקלטה אמיתית, שום התקן.
import pytest

pytestmark = [pytest.mark.filterwarnings("ignore::DeprecationWarning")]

FAKE = """() => {
  window.__posts = [];
  let replay = false, recording = false, marks = 0;
  const settings = {engine: 'ffmpeg', source: 'device', screen_index: 0, fps: 60, console: 'ps5', device_video: 'HD60 X',
                    device_audio: 'HD60 X Audio', game_audio: true, mic: '', facecam: '', codec: 'hevc', quality: 22,
                    replay_seconds: 60, replay_max_gb: 8, hotkey_save_replay: 'ctrl+alt+s', hotkey_toggle_record: 'ctrl+alt+r', hotkey_mark_moment: 'ctrl+alt+m'};
  const consoles = [{id: 'ps5', label: 'PlayStation 5', note: 'כבה HDCP'}, {id: 'switch', label: 'Nintendo Switch', note: 'בעגינה'}];
  const devices = {video: [{name: 'HD60 X', alternative: '@a'}, {name: 'Webcam', alternative: '@c'}],
                   audio: [{name: 'HD60 X Audio', alternative: '@b'}, {name: 'Mic', alternative: '@d'}]};
  const status = () => ({engine: 'ffmpeg', recording, marks, replay, replay_buffered_seconds: replay ? 24 : 0, error: null,
                         last_saved: null, hotkeys: replay});
  const realFetch = window.fetch;
  const json = (body, code = 200) => Promise.resolve(new Response(JSON.stringify(body), {status: code, headers: {'Content-Type': 'application/json'}}));
  window.fetch = (url, options = {}) => {
    const u = String(url);
    if ((options.method || 'GET') === 'POST' && u.startsWith('/api/recording/')) {
      const body = JSON.parse(options.body || '{}');
      window.__posts.push([u, body]);
      if (u.endsWith('/check')) return json({checks: [{id: 'disk', state: 'ok', text: 'מקום פנוי: 90 GB', fix: ''},
        {id: 'mic', state: 'warn', text: 'מיקרופון: לא נשמע כלום', fix: 'ודא שהוא לא מושתק ושהעוצמה שלו ב-Windows לא על אפס'}]});
      if (u.endsWith('/replay/start')) replay = true;
      if (u.endsWith('/record/start')) recording = true;
      if (u.endsWith('/record/mark')) marks += 1;
      if (u.endsWith('/settings')) return json({settings: Object.assign(settings, body)});
      return json(status());
    }
    if (u === '/api/recording/settings') return json({settings, loopback: true, consoles, obs_password: false});
    if (u === '/api/recording/devices') return json(devices);
    if (u === '/api/recording/status') return json(status());
    if (u === '/api/recording/screens') return json({screens: [{index: 0, primary: true, width: 2560, height: 1440, hz: 165}, {index: 1, primary: false, width: 1920, height: 1080, hz: 60}]});
    return realFetch(url, options);
  };
}"""


# התמונות של המסכים הן <img> ולא fetch, ולכן נחסמות כאן: בדיקה לא מצלמת את שולחן העבודה האמיתי
def _open(page):
    page.context.route("**/api/recording/screens/*/picture", lambda route: route.fulfill(status=404, body=""))
    page.evaluate("() => closeVeEditor()")
    page.evaluate(FAKE)
    page.evaluate("() => switchTab('recording')")
    page.wait_for_function("() => document.querySelectorAll('#recDeviceVideo option').length === 3")


def test_a_console_capture_card_setup_is_shown_and_replay_runs(editor_page):
    page = editor_page
    _open(page)
    assert page.is_visible("#recDeviceFields") and page.is_hidden("#recScreenFields")
    assert page.input_value("#recConsole") == "ps5" and page.inner_text("#recConsoleNote") == "כבה HDCP"
    assert page.input_value("#recDeviceVideo") == "HD60 X" and page.input_value("#recDeviceAudio") == "HD60 X Audio"
    assert page.is_disabled("#recReplaySave")
    page.click("#recReplayStart")
    page.wait_for_function("() => !document.getElementById('recReplaySave').disabled")
    assert "24" in page.inner_text("#recStatus")
    page.click("#recReplaySave")
    page.wait_for_function("() => window.__posts.length === 2")
    assert [p[0] for p in page.evaluate("() => window.__posts")] == ["/api/recording/replay/start", "/api/recording/replay/save"]


def test_settings_are_saved_from_the_form(editor_page):
    page = editor_page
    _open(page)
    page.click(".rec-source >> nth=1")
    assert page.is_visible("#recScreenFields") and page.is_hidden("#recDeviceFields")
    page.click("#recAdvanced > summary")
    page.fill("#recFps", "30")
    page.press("#recFps", "Tab")                                                  # 2.5: נשמר לבד, בלי כפתור "שמור"
    page.wait_for_function("() => window.__posts.some((p) => p[0] === '/api/recording/settings' && p[1].fps === 30)")
    sent = page.evaluate("() => window.__posts.at(-1)[1]")
    assert sent["source"] == "screen" and sent["screen_index"] == 1 and sent["console"] == "ps5"


def test_obs_engine_shows_the_scenes_section(editor_page):
    page = editor_page
    _open(page)
    page.click("#recAdvanced > summary")
    page.select_option("#recEngine", "obs")
    assert page.is_visible("#recObsSection") and page.is_hidden("#recFfmpegFields")


def test_the_obs_password_is_saved_from_the_screen_and_the_field_is_cleared(editor_page):
    """18.11.2026: שדה לסיסמת ה-WebSocket של OBS. אחרי השמירה השדה מתרוקן, והמסך אומר רק שיש סיסמה שמורה."""
    page = editor_page
    _open(page)
    page.click("#recAdvanced > summary")
    page.select_option("#recEngine", "obs")
    assert page.get_attribute("#recObsPassword", "type") == "password"
    assert page.inner_text("#recObsPasswordState") == "עדיין לא נשמרה סיסמה"
    page.click("#recObsPasswordSave")                                            # שדה ריק: לא נשלח כלום
    assert not any(p[0].endswith("/obs/password") for p in page.evaluate("() => window.__posts"))
    page.fill("#recObsPassword", "from-obs")
    page.click("#recObsPasswordSave")
    page.wait_for_function("() => document.getElementById('recObsPasswordState').textContent === 'יש סיסמה שמורה'")
    sent = [p[1] for p in page.evaluate("() => window.__posts") if p[0] == "/api/recording/obs/password"]
    assert sent == [{"password": "from-obs"}] and page.input_value("#recObsPassword") == ""


def test_saving_before_the_device_lists_arrive_keeps_the_saved_devices(editor_page):
    page = editor_page
    page.evaluate("() => closeVeEditor()")
    page.evaluate(FAKE)
    page.context.route("**/api/recording/screens/*/picture", lambda route: route.fulfill(status=404, body=""))
    page.evaluate("""() => {
      const inner = window.fetch;
      window.fetch = (url, options) => String(url) === '/api/recording/devices' ? new Promise(() => {}) : inner(url, options);
    }""")
    page.evaluate("() => switchTab('recording')")
    page.wait_for_function("() => (document.getElementById('recReplaySeconds') || {}).value === '60'")
    page.evaluate("() => saveRecSettings()")
    page.wait_for_function("() => window.__posts.length === 1")
    sent = page.evaluate("() => window.__posts[0][1]")
    assert sent["device_video"] == "HD60 X" and sent["device_audio"] == "HD60 X Audio"


def test_the_buttons_are_off_while_an_action_runs(editor_page):
    page = editor_page
    _open(page)
    page.evaluate("""() => {
      const inner = window.fetch;
      window.__starts = 0;
      window.fetch = (url, options) => {
        if (!String(url).endsWith('/record/start')) return inner(url, options);
        window.__starts++;
        return new Promise((done) => { window.__finish = () => done(inner(url, options)); });
      };
    }""")
    page.click("#recRecordStart")
    page.evaluate("() => refreshRecStatus()")                 # הרענון של כל 2 שניות לא מדליק אותם בחזרה
    assert page.is_disabled("#recRecordStart") and page.is_disabled("#recReplayStart")
    page.evaluate("() => recAction('record/start')")
    page.evaluate("() => window.__finish()")
    page.wait_for_function("() => !document.getElementById('recReplayStart').disabled")
    assert page.evaluate("() => window.__starts") == 1


def test_choosing_obs_is_saved_and_connects(editor_page):
    page = editor_page
    _open(page)
    page.click("#recAdvanced > summary")
    page.select_option("#recEngine", "obs")
    page.wait_for_function("() => window.__posts.some((p) => p[0] === '/api/recording/settings' && p[1].engine === 'obs')")
    page.wait_for_function("() => document.getElementById('recScenes').textContent.trim().length > 0")


def test_a_moment_can_be_marked_only_while_recording(editor_page):
    page = editor_page
    _open(page)
    assert page.is_disabled("#recMark") and page.input_value("#recHotkeyMark") == "ctrl+alt+m"
    page.click("#recRecordStart")
    page.wait_for_function("() => !document.getElementById('recMark').disabled")
    page.click("#recMark")
    page.wait_for_function("() => document.getElementById('recStatus').textContent.includes('סומנו 1 רגעים')")


def test_the_check_before_recording_says_what_to_fix(editor_page):
    page = editor_page
    _open(page)
    page.click("#recCheck")
    page.wait_for_selector(".rec-check.warn")
    assert page.locator(".rec-check").count() == 2 and "לא מושתק" in page.inner_text(".rec-check.warn")
    assert page.is_enabled("#recCheck")


# --- 29.12.2026 (2.5): המקור מתמונות, מקש בלחיצה, ומד עוצמה ---

def test_screens_are_chosen_by_name_and_size(editor_page):
    page = editor_page
    _open(page)
    page.wait_for_function("() => document.querySelectorAll('.rec-source').length === 3")
    cards = page.eval_on_selector_all(".rec-source", "els => els.map(e => [e.querySelector('b').textContent, e.lastChild.textContent, e.getAttribute('aria-checked')])")
    assert cards == [["המסך הראשי", "2560×1440, 165 הרץ", "false"], ["מסך 2", "1920×1080, 60 הרץ", "false"], ["קונסולה", "HD60 X", "true"]]
    page.click(".rec-source >> nth=0")
    page.keyboard.press("ArrowDown")
    assert page.evaluate("() => [document.activeElement.querySelector('b').textContent, _readRecForm().source, _readRecForm().screen_index]") == ["מסך 2", "screen", 1]


def test_a_hotkey_is_set_by_pressing_it(editor_page):
    page = editor_page
    _open(page)
    page.click("#recHotkeyMark")
    page.keyboard.press("m")                                       # בלי Ctrl / Alt / Shift - היה מופעל בזמן הקלדה
    assert page.input_value("#recHotkeyMark") == "ctrl+alt+m" and "Ctrl" in page.inner_text("#recKeyNote")
    page.keyboard.press("Control+Alt+s")                           # תפוס: שמירת קליפ
    assert page.input_value("#recHotkeyMark") == "ctrl+alt+m" and "בשימוש" in page.inner_text("#recKeyNote")
    page.keyboard.press("Control+Shift+F9")
    assert page.input_value("#recHotkeyMark") == "ctrl+shift+f9"
    page.wait_for_function("() => window.__posts.some((p) => p[1].hotkey_mark_moment === 'ctrl+shift+f9')")


def test_the_microphone_meter_follows_the_stream_and_stops(editor_page):
    page = editor_page
    _open(page)
    page.click("#recMeterBtn")
    assert "בחר מיקרופון" in page.inner_text("#recMeterNote")
    page.evaluate("""() => { const inner = window.fetch;
      window.fetch = (url, options = {}) => {
        if (!String(url).endsWith('/mic_level')) return inner(url, options);
        window.__mic = JSON.parse(options.body).mic;
        const body = new ReadableStream({start(c) { window.__push = (text) => c.enqueue(new TextEncoder().encode(text)); options.signal.addEventListener('abort', () => { window.__closed = true; c.error(new DOMException('', 'AbortError')); }); }});
        return Promise.resolve(new Response(body));
      }; }""")
    page.select_option("#recMic", "Mic")
    page.click("#recMeterBtn")
    page.evaluate("() => window.__push('-90\\n-20\\n')")
    page.wait_for_function("() => document.getElementById('recMeter').getAttribute('aria-valuenow') === '-20'")
    assert page.evaluate("() => window.__mic") == "Mic" and page.inner_text("#recMeterNote") == "העוצמה טובה."
    page.evaluate("() => window.__push('-1\\n')")
    page.wait_for_function("() => document.getElementById('recMeter').dataset.state === 'loud'")
    page.click("#recMeterBtn")
    page.wait_for_function("() => window.__closed && document.getElementById('recMeter').hidden")


def test_settings_are_locked_while_recording_and_the_last_clip_is_offered(editor_page):
    page = editor_page
    _open(page)
    page.evaluate("() => _renderRecStatus({recording: true, replay: false, last_saved: 'C:\\\\clips\\\\My clip.mp4'})")
    assert page.evaluate("() => document.getElementById('recForm').inert") and page.is_visible("#recLocked")
    assert page.is_visible("#recRecordStop") and page.is_hidden("#recRecordStart")
    assert page.inner_text("#recLastName") == "My clip.mp4"
    page.evaluate("() => _renderRecStatus({recording: false, replay: false, last_saved: null})")
    assert not page.evaluate("() => document.getElementById('recForm').inert") and page.is_hidden("#recLast")


@pytest.mark.parametrize("width", [1440, 900, 390])
def test_the_recording_screen_fits_and_has_no_hebrew_in_english(editor_page, width):
    from tests.web.test_web_app_english_screens_browser import HEBREW_SHOWN, _english
    page = editor_page
    page.set_viewport_size({"width": width, "height": 900})
    _english(page)
    _open(page)
    page.evaluate("() => { document.getElementById('recAdvanced').open = true; _renderRecStatus({recording: false, replay: true, replay_buffered_seconds: 5, hotkeys: true, last_saved: 'C:/a/b.mp4'}); }")
    shown = [text for text in page.evaluate(HEBREW_SHOWN) if text not in ("כבה HDCP", "בעגינה")]   # ההערות של הקונסולות מזויפות בעברית
    assert shown == []
    assert page.evaluate("() => document.querySelector('.rec-screen').scrollWidth <= document.querySelector('.rec-screen').clientWidth")
