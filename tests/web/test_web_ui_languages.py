# tests/web/test_web_ui_languages.py
#
# 28.12.2026 (2.5): שפות נוספות לממשק (utils/shared/ui_catalog.py) - קובץ לכל שפה, מפתח באנגלית, ונפילה לאנגלית.
import importlib.util
import json
import os
import shutil

import pytest

from tests import PROJECT_ROOT
from tests.web_app_support import client
from utils.shared import ui_catalog

REAL_DIR = ui_catalog.I18N_DIR


@pytest.fixture
def languages(tmp_path, monkeypatch):
    """תיקיית תרגומים זמנית עם האנגלית האמיתית; write(code, strings) מוסיפה שפה"""
    shutil.copy(os.path.join(REAL_DIR, "en.json"), tmp_path)
    monkeypatch.setattr(ui_catalog, "I18N_DIR", str(tmp_path))

    def write(code, strings):
        (tmp_path / f"{code}.json").write_text(json.dumps({"strings": strings}, ensure_ascii=False), encoding="utf-8")
    return write


def _status_tool():
    spec = importlib.util.spec_from_file_location("i18n_status", os.path.join(PROJECT_ROOT, "dev", "i18n_status.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_only_a_language_with_a_file_is_offered(languages):
    assert [lang.code for lang in ui_catalog.available()] == ["he", "en"]
    languages("es", {})
    assert [lang.code for lang in ui_catalog.available()] == ["he", "en", "es"]
    assert client.get("/api/ui_strings/es").status_code == 200
    for code in ("de", "he", "xx", "../en"):
        assert client.get(f"/api/ui_strings/{code}").status_code == 404
    assert [ui_catalog.normalize(c) for c in ("es", "de", None, "../en")] == ["es", "he", "he", "he"]
    assert [ui_catalog.base(c) for c in ("es", "en", "he", "de")] == ["en", "en", "he", "he"]


def test_the_page_gets_its_language_and_english_for_the_rest(languages):
    languages("es", {"What are we editing today?": "¿Qué editamos hoy?", "Filter ($1)": "Filtro ($1)"})
    data = client.get("/api/ui_strings/es").json()
    english = client.get("/api/ui_strings/en").json()
    assert data["exact"]["מה נערוך היום?"] == "¿Qué editamos hoy?"
    assert set(data["exact"]) == set(english["exact"]) and [p[0] for p in data["patterns"]] == [p[0] for p in english["patterns"]]
    assert "Filtro ($1)" in [text for _, text in data["patterns"]]
    changed = [k for k in english["exact"] if data["exact"][k] != english["exact"][k]]
    assert changed == ["מה נערוך היום?"]


def test_the_servers_own_texts_follow_the_language(languages):
    from dataviz.i18n_en import EN, tr
    help_en = client.get("/api/video_editor/field_help_en").json()
    key, field = next(iter(help_en["fields"].items()))
    languages("es", {EN["סוג תרשים"]: "Tipo de gráfico", field["term"]: "Término"})
    assert tr("סוג תרשים", "es") == "Tipo de gráfico" and tr("כהה", "es") == "Dark"
    assert (tr("סוג תרשים", "en"), tr("סוג תרשים", "he")) == ("Chart type", "סוג תרשים")
    assert client.get("/api/video_editor/field_help_en?lang=es").json()["fields"][key] == {"term": "Término", "tooltip": field["tooltip"]}
    sections = json.dumps(client.get("/api/dataviz/help?lang=es").json(), ensure_ascii=False)
    assert "Tipo de gráfico" in sections and "סוג תרשים" not in sections


def test_problems_finds_what_a_translator_can_get_wrong(languages):
    good = "Filter ($1)"
    languages("es", {good: "Filtro", "No such text any more": "x", "Title": " ", "Subtitle": "כותרת"})
    found = ui_catalog.problems("es")
    assert len(found) == 4 and sum("המציינים" in f for f in found) == 1
    languages("es", {"No clips in workspace/clips yet.": "Aún no hay clips en el espacio de trabajo/clips."})
    assert ["נתיב" in f for f in ui_catalog.problems("es")] == [True]                                   # אין תיקייה בשם הזה
    languages("es", {good: "($1) Filtro"})
    assert ui_catalog.problems("es") == []


def test_the_status_tool_writes_what_is_missing_and_merges_it_back(languages, tmp_path, capsys):
    tool = _status_tool()
    languages("es", {"Title": "Título", "No such text any more": "x"})
    assert tool.main(["es", "--missing"]) == 0
    template = json.loads(capsys.readouterr().out)
    assert "Title" not in template and set(template.values()) == {""} and len(template) > 4000
    filled = tmp_path / "filled.json"
    filled.write_text(json.dumps({**template, "Subtitle": "Subtítulo"}), encoding="utf-8")
    assert tool.main(["es", "--merge", str(filled)]) == 0
    assert json.loads((tmp_path / "es.json").read_text(encoding="utf-8"))["strings"] == {"Title": "Título", "Subtitle": "Subtítulo"}


@pytest.mark.parametrize("code", [lang.code for lang in ui_catalog.available() if lang.code not in ("he", "en")] or [None])
def test_every_shipped_translation_is_complete_and_valid(code):
    if code is None:
        pytest.skip("אין עדיין שפה נוספת")
    assert ui_catalog.problems(code) == []
    assert _status_tool().missing(code) == []
