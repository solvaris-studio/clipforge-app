# tests/dataviz/test_web_app_dataviz_edit_view_layout_browser.py
#
# 23.10.2026, המלצה 8: "✏️ עריכה" (עורך רחב - רשימת הפרקים מתקפלת, ההגדרות רחבות מהתצוגה והעורך נפתח) ו-"👁 צפייה" (רק
# התצוגה החיה, ברוחב מלא) בלחיצה אחת בסרגל העליון; לחיצה נוספת - חזרה לפריסה הרגילה. הבחירה נשמרת לטעינה הבאה.
# xdist-group: workspace
import pytest

from tests.dataviz_helpers import write_episode

pytestmark = [pytest.mark.filterwarnings("ignore::DeprecationWarning"), pytest.mark.xdist_group("workspace")]

_WIDTHS = """() => Object.fromEntries([['episodes', '.dvz-episodes-pane'], ['preview', '#dvzPreviewPane'], ['settings', '#dvzControls']]
    .map(([k, sel]) => [k, Math.round(document.querySelector(sel).getBoundingClientRect().width)]))"""


@pytest.fixture
def screen(editor_server, tmp_path, monkeypatch):
    web_app = editor_server["web_app"]
    data, workspace = tmp_path / "data", tmp_path / "workspace"
    (data / "dataviz_episodes").mkdir(parents=True)
    workspace.mkdir()
    write_episode(data / "dataviz_episodes", name="alpha")
    monkeypatch.setattr(web_app, "DATA_DIR", str(data))
    monkeypatch.setattr(web_app, "WORKSPACE_DIR", str(workspace))
    return data


def _open(page):
    page.set_viewport_size({"width": 1600, "height": 900})
    page.evaluate("() => { localStorage.setItem('dvzMode', 'regular'); localStorage.removeItem('dvzLayout'); closeVeEditor(); switchTab('dataviz'); }")
    page.wait_for_selector("#dvzEpisodes .dvz-card")
    page.wait_for_function("() => dvzState.selected === 'alpha' && !document.getElementById('dvzControls').hidden")


def test_edit_and_view_layouts_in_one_click_and_back(editor_page, screen):
    page = editor_page
    _open(page)
    page.click("#dvzLayoutEditBtn")                                             # קודם: אין כפתור כזה
    page.wait_for_function("() => document.getElementById('dvzEditor').open && dvzEd.data")
    edit = page.evaluate(_WIDTHS)
    assert edit["episodes"] == 0 and edit["settings"] > edit["preview"] * 1.3, edit   # עורך רחב
    assert page.get_attribute("#dvzLayoutEditBtn", "aria-pressed") == "true"
    page.click("#dvzLayoutViewBtn")
    view = page.evaluate(_WIDTHS)
    studio = page.evaluate("() => Math.round(document.querySelector('.dvz-studio').getBoundingClientRect().width)")
    assert view["episodes"] == 0 and view["settings"] == 0 and view["preview"] >= studio - 2, (view, studio)   # רק התצוגה
    page.click("#dvzLayoutViewBtn")                                             # לחיצה נוספת - חזרה
    assert page.evaluate("() => document.querySelector('.dvz-studio').dataset.layout") is None
    assert page.evaluate(_WIDTHS)["settings"] > 0


def test_the_layout_is_kept_for_the_next_load(editor_page, screen):
    page = editor_page
    _open(page)
    page.click("#dvzLayoutViewBtn")
    page.reload()
    page.wait_for_function("() => typeof switchTab === 'function'")
    page.evaluate("() => { closeVeEditor(); switchTab('dataviz'); }")
    page.wait_for_function("() => document.querySelector('.dvz-studio') && document.querySelector('.dvz-studio').dataset.layout === 'view'")
    assert page.get_attribute("#dvzLayoutViewBtn", "aria-pressed") == "true"


def test_the_three_parts_keep_the_episode_list_and_the_bar_reads_left_to_right(editor_page, screen):
    # 2.5: עריכה / תוצרים / פרסום במקום עמוד ארוך אחד. קודם: התוצרים והפרסום מתחת לעורך, מחוץ למסך
    page = editor_page
    _open(page)
    shown = lambda: page.evaluate("() => [...document.querySelectorAll('#dvzStudio > .dvz-pane')].filter(e => e.offsetWidth).map(e => e.className.match(/dvz-(\\w+)-pane/)[1])")  # noqa: E731
    assert shown() == ["episodes", "preview", "settings"]
    page.evaluate("() => { document.getElementById('dvzEditor').open = true; }")      # העורך הפתוח מקפל את הרשימה - רק בעריכה
    assert shown() == ["preview", "settings"]
    page.click("#dvzViews [data-view=outputs]")
    assert shown() == ["episodes", "outputs"] and not page.is_visible(".dvz-layout-toggle")
    page.click("#dvzViews [data-view=publish]")
    assert shown() == ["episodes", "publish"] and page.is_visible("#dvzPublishEmpty")
    page.evaluate("() => dvzEditField('title')")                                      # קיצור לשדה מחזיר לעריכה
    assert shown() == ["preview", "settings"]
    assert page.evaluate("() => [document.documentElement.dir, getComputedStyle(document.getElementById('dvzPreviewPos')).direction]") == ["rtl", "ltr"]
    page.evaluate("() => { document.activeElement.blur(); document.getElementById('dvzPreviewPos').value = '500'; }")
    page.keyboard.press("ArrowRight")
    assert page.evaluate("() => document.getElementById('dvzPreviewPos').value") == "510"   # ימינה = קדימה, כמו הסרגל עצמו
