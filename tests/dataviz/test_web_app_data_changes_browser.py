# tests/dataviz/test_web_app_data_changes_browser.py
#
# 28.12.2026 (2.5): לשונית הנתונים והעורך בדפדפן - טווח מוכן ממלא את התאריכים, סינון לפי קטגוריה נשמר, ומשפט לכל אירוע.
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")

from tests.dataviz_helpers import write_episode  # noqa: E402

VIDEO = {"video": {"width": 640, "height": 400, "fps": 10, "dpi": 40}}
pytestmark = [pytest.mark.browser, pytest.mark.xdist_group("browser")]


@pytest.fixture
def screen(editor_server, tmp_path, monkeypatch):
    web_app = editor_server["web_app"]
    data, workspace = tmp_path / "data", tmp_path / "workspace"
    (data / "dataviz_episodes").mkdir(parents=True)
    workspace.mkdir()
    folder = write_episode(data / "dataviz_episodes", name="cities", overrides={"title": "ערים", **VIDEO, "sources": [
        {"path": "cities.csv", "time": {"column": "date"}, "value": {"column": "value"}, "entity": {"column": "city"}}],
        "events": [{"date": "2012-01-01", "label": "הכביש נפתח"}]})
    with open(os.path.join(folder, "cities.csv"), "w", encoding="utf-8") as f:
        f.write("date,city,region,value\n" + "".join(f"{2001 + i}-01-01,{'AB'[i % 2]},{('North', 'South')[i % 2]},{i + 1}\n" for i in range(20)))
    monkeypatch.setattr(web_app, "DATA_DIR", str(data))
    monkeypatch.setattr(web_app, "WORKSPACE_DIR", str(workspace))
    monkeypatch.setenv("CLIPFORGE_WORKSPACE_DIR", str(workspace))
    return data


def _saved(screen):
    return json.loads((screen / "dataviz_overrides" / "cities.json").read_text(encoding="utf-8"))


def test_ranges_filter_and_event_sentences(editor_page, screen):
    page = editor_page
    page.evaluate("() => { closeVeEditor(); switchTab('dataviz'); }")
    page.wait_for_selector(".dvz-card")
    page.evaluate("() => { document.getElementById('dvzEditor').open = true; dvzLoadEditor(); }")
    page.wait_for_selector("#dvzEditorTabs button[data-tab='story']")

    page.evaluate("() => document.querySelector('[data-range=\"last_5\"]').click()")
    page.wait_for_function("() => dvzEd.draft['timeline.start'] === '2015-01-02'")
    assert page.input_value("#dvzF-timeline-start") == "2015-01-02"
    page.evaluate("() => document.querySelector('[data-range=\"all\"]').click()")
    page.wait_for_function("() => !dvzEd.draft['timeline.start']")

    page.click("#dvzEditorTabs button[data-tab='story']")
    assert page.input_value("#dvzScriptDraftScope") == "all" and not page.is_checked("#dvzScriptDraftAi")
    page.select_option("#dvzScriptDraftScope", "events")
    page.click("#dvzScriptDraftBtn")
    page.wait_for_function("() => (dvzEd.draft['story.script'] || []).length === 1")
    assert page.evaluate("() => dvzEd.draft['story.script'][0].text").startswith("הכביש נפתח. במקום הראשון")

    page.evaluate("() => { const box = document.createElement('div'); box.id = 'srcBox'; document.getElementById('dvzEditor').before(box);"
                  " return _dvzSourcesView().then(v => box.append(v)); }")
    page.click("#srcBox .dvz-filter-source")
    page.uncheck("#srcBox .dvz-filter-value input[value='South']")
    page.click("#srcBox .dvz-filter-edit .btn-primary")
    page.wait_for_function("() => document.getElementById('dvzDataStatus').textContent.includes('הסינון נשמר')")
    assert _saved(screen)["sources"][0]["filter"] == {"region": ["North"]}

    page.evaluate("""() => { const box = document.createElement('div'); box.id = 'chgBox'; document.getElementById('dvzEditor').before(box);
      box.append(_dvzChangesView({added: 1, removed: 0, changed: 1, same: 3, before: ['2001-01-01', '2020-01-01'], after: ['2001-01-01', '2021-01-01'],
        rows: [{date: '2021-01-01', entity: 'A', kind: 'added', before: null, after: 4}, {date: '2020-01-01', entity: 'B', kind: 'changed', before: 1, after: 2.5}]})); }""")
    text = page.inner_text("#chgBox")
    assert "נוספו: 1" in text and "2021-01-01" in text and "נמחקו" not in text
