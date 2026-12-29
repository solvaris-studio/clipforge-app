# tests/web/test_web_app_after_desktop_browser.py
#
# 2.5: האפליקציה השולחנית הוסרה. מה שנשאר ממנה בדפדפן: שפת ברירת המחדל, ושעות משחק שכבר נספרו.
import pytest

pytestmark = [pytest.mark.filterwarnings("ignore::DeprecationWarning")]


def test_the_default_language_is_chosen_in_the_settings_and_saved(editor_page):
    page = editor_page
    page.evaluate("() => { closeVeEditor(); switchTab('globalsettings'); }")
    page.wait_for_function("() => document.getElementById('gsLanguage')?.value === 'he'")
    page.select_option("#gsLanguage", "de")
    page.wait_for_function("async () => (await (await fetch('/api/settings/style')).json()).language === 'de'")
    page.select_option("#gsLanguage", "he")
    page.wait_for_function("async () => (await (await fetch('/api/settings/style')).json()).language === 'he'")


def test_hours_played_show_only_when_there_are_some(editor_page):
    page = editor_page
    page.evaluate("() => loadGamePlaytime()")
    assert page.evaluate("() => document.getElementById('gamePlaytime').hidden")
    page.evaluate("""() => { const real = window.fetch;   // לא page.route: ה-service worker עונה לפניו
        window.fetch = (url, opts) => String(url).includes('/api/game_playtime')
            ? Promise.resolve(new Response('[{"game": "<b>Minecraft</b>", "hours": 2.04}]')) : real(url, opts); }""")
    page.evaluate("() => loadGamePlaytime()")
    assert not page.evaluate("() => document.getElementById('gamePlaytime').hidden")
    assert "<b>Minecraft</b>: 2.0" in page.evaluate("() => document.getElementById('gamePlaytimeList').textContent")


def test_json_is_an_expert_tool_and_play_comes_before_the_time_bar(editor_page):
    page = editor_page
    shown = "() => document.getElementById('veRemoveRangesJsonToggle').checkVisibility()"
    page.evaluate("() => { setVeMode('regular'); document.querySelectorAll('#veCategories details').forEach((d) => { d.open = true; }); }")
    assert not page.evaluate(shown)
    page.evaluate("() => setVeMode('advanced')")
    page.evaluate("() => document.getElementById('veRemoveRangesJsonToggle').scrollIntoView()")
    assert "ve-rare" in page.get_attribute("#veRemoveRangesJsonToggle", "class")
    page.evaluate("() => { closeVeEditor(); switchTab('dataviz'); }")
    page.wait_for_function("() => !!document.getElementById('dvzAnimateBtn')")
    assert page.evaluate("() => document.getElementById('dvzAnimateBtn').nextElementSibling.classList.contains('dvz-slider-wrap')")
