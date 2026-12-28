# tests/dataviz/test_dataviz_data_changes.py
#
# 28.12.2026 (2.5): מה השתנה בין שתי גרסאות נתונים, טווחי זמן מוכנים, סינון לפי קטגוריה (issue 5) ומשפט לכל אירוע.
import os

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from dataviz import narration
from dataviz.web import data as dd
from dataviz.web import data_diff, history, narration_draft, ranges
from dataviz.web import episodes as de
from entrypoints import web_app
from entrypoints.web_app import app
from tests.dataviz_helpers import write_episode

client = TestClient(app)
client.cookies.set("web_app_token", web_app.ACCESS_TOKEN)
web_app.limiter.enabled = False

CSV = "date,city,region,value\n2021-01-01,A,North,10\n2021-01-02,B,South,20\n2021-01-03,A,North,30\n2021-01-04,C,South,5\n"


@pytest.fixture
def env(tmp_path, monkeypatch):
    data = tmp_path / "data"
    (data / "dataviz_episodes").mkdir(parents=True)
    monkeypatch.setattr(web_app, "DATA_DIR", str(data))
    folder = write_episode(data / "dataviz_episodes", name="tiny", overrides={
        "sources": [{"path": "cities.csv", "time": {"column": "date"}, "value": {"column": "value"}, "entity": {"column": "city"}}],
        "events": [{"date": "2021-01-03", "label": "הכביש נפתח"}, {"date": "2030-01-01", "label": "אחרי הסוף"}]})
    with open(os.path.join(folder, "cities.csv"), "w", encoding="utf-8") as f:
        f.write(CSV)
    return {"data": str(data), "folder": folder}


def _points(*rows):
    return pd.DataFrame([(pd.Timestamp(d), e, v) for d, e, v in rows], columns=["time", "entity", "value"])


def test_changes_name_what_was_added_removed_and_changed():
    result = data_diff.table_changes(_points(("2021-01-01", "A", 1.0), ("2021-01-02", "A", 2.0), ("2021-01-02", "B", 3.0)),
                                     _points(("2021-01-01", "A", 1.0), ("2021-01-02", "A", 7.0), ("2021-01-05", "B", 3.0)))
    assert (result["added"], result["removed"], result["changed"], result["same"]) == (1, 1, 1, 1)
    assert [(r["date"], r["entity"], r["kind"], r["before"], r["after"]) for r in result["rows"]] == [
        ("2021-01-02", "A", "changed", 2.0, 7.0), ("2021-01-02", "B", "removed", 3.0, None), ("2021-01-05", "B", "added", None, 3.0)]
    assert result["after"] == ["2021-01-01", "2021-01-05"]


def test_new_data_shows_the_changes_before_it_is_saved_and_later_in_the_history(env):
    changed = CSV.replace("B,South,20", "B,South,25") + "2021-01-05,A,North,1\n"
    preview = dd.update_data(env["data"], "tiny", 0, changed, confirm=False)
    assert preview["saved"] is False and (preview["changes"]["added"], preview["changes"]["changed"], preview["changes"]["removed"]) == (1, 1, 0)
    de.update_override_fields(env["data"], "tiny", {"title": "לפני"}, [])
    dd.update_data(env["data"], "tiny", 0, changed, confirm=True)
    versions = history.versions(env["data"], "tiny")["versions"]
    diffs = [history.diff(env["data"], "tiny", v["id"]) for v in versions]
    assert any(d.get("data", {}).get("added") == 1 for d in diffs)
    assert "data" not in diffs[0]                                      # הגרסה הנוכחית - אותם נתונים


def test_the_history_still_opens_when_an_old_data_file_is_gone(env):
    dd.update_data(env["data"], "tiny", 0, CSV + "2021-01-05,A,North,1\n", confirm=True)
    saved = de.load_overrides_for_path(env["folder"])["sources"][0]["path"]
    dd.update_data(env["data"], "tiny", 0, CSV, confirm=True)
    os.remove(saved)
    diffs = [history.diff(env["data"], "tiny", v["id"]) for v in history.versions(env["data"], "tiny")["versions"]]
    assert any("data_error" in d and d["changes"] for d in diffs)


@pytest.mark.parametrize("first,last,expected", [
    ("1990-01-01", "2024-12-31", {"last_5": "2020-01-01", "last_10": "2015-01-01", "since_2000": "2000-01-01", "all": ""}),
    ("2018-03-01", "2024-12-31", {"last_5": "2020-01-01", "last_10": "", "since_2000": "", "all": ""}),
    ("1980-01-01", "1995-12-31", {"last_5": "1991-01-01", "last_10": "1986-01-01", "since_2000": None, "all": ""}),
])
def test_each_preset_range(first, last, expected):
    result = ranges.preset_ranges(pd.Timestamp(first), pd.Timestamp(last))
    assert {k: v and v["start"] for k, v in result.items()} == expected
    assert all(v["end"] == "" for v in result.values() if v)


def test_presets_come_from_all_the_data_even_when_a_range_is_set(env):
    de.update_override_fields(env["data"], "tiny", {"timeline.start": "2021-01-03"}, [])
    body = client.get("/api/dataviz/episodes/data", params={"episode": "tiny", "part": "ranges"}).json()["data"]
    assert (body["first"], body["last"]) == ("2021-01-01", "2021-01-04") and body["presets"]["all"] == {"start": "", "end": ""}


def test_a_category_filter_keeps_only_the_chosen_rows(env):
    source = dd.sources_overview(env["folder"], {})[0]
    region = next(c for c in source["categories"] if c["column"] == "region")
    assert [(v["value"], v["rows"], v["on"]) for v in region["values"]] == [("North", 2, True), ("South", 2, True)]
    assert not any(c["column"] in ("date", "value") for c in source["categories"])
    post = lambda **body: client.post("/api/dataviz/episodes/source_filter", json={"episode": "tiny", "source": 0, "column": "region", **body})
    assert post(values=["North"]).json()["filter"] == {"region": ["North"]}
    after = dd.sources_overview(env["folder"], de.load_overrides_for_path(env["folder"]))[0]
    assert (after["valid_rows"], after["filtered_rows"], after["dropped_rows"]) == (2, 2, 0)      # סוננו, לא "נזרקו"
    assert [v["on"] for v in next(c for c in after["categories"] if c["column"] == "region")["values"]] == [True, False]
    assert post(values=[]).status_code == 400 and post(values=["West"]).status_code == 400 and post(values=["North"], column="x").status_code == 400
    assert post(values=["North", "South"]).json()["filter"] == {}                                 # הכול = בלי סינון


def test_a_number_category_stays_a_number(env):
    dd.update_data(env["data"], "tiny", 0, CSV.replace("North", "1").replace("South", "2"), confirm=True)
    assert ranges.set_filter(env["data"], "tiny", 0, "region", ["2"])["filter"] == {"region": [2]}
    assert dd.sources_overview(env["folder"], de.load_overrides_for_path(env["folder"]))[0]["valid_rows"] == 2


def test_a_sentence_for_every_event_without_sending_anything(env):
    def never(prompt):
        raise AssertionError("nothing may be sent")
    result = narration_draft.draft(env["folder"], {}, ask=never, scope="events", gemini=False)
    assert [(line["date"], line["text"]) for line in result["lines"]] == [("2021-01-03", "הכביש נפתח. במקום הראשון: A (40).")]
    both = narration_draft.draft(env["folder"], {}, ask=never, scope="all", gemini=False)["lines"]
    assert both[0]["seconds"] <= both[-1]["seconds"] and sum(line["kind"] == "event" for line in both) == 1


def test_a_script_line_replaces_the_event_label_at_the_same_moment():
    spans = [{"kind": "event", "start": 2.0, "text": "e", "label": "אירוע"}, {"kind": "script", "start": 2.0, "text": "משפט"},
             {"kind": "event", "start": 9.0, "text": "e", "label": "אחר"}]
    assert narration.narration_lines(spans) == [(2.0, "משפט"), (9.0, "אחר")]
