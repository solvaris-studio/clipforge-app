# tests/bot/test_script_metadata.py
#
# get_script_metadata() מחזיר את השם כמו שהוא: הוא נכנס גם לטקסטים שמורכבים אחר כך, ומי שמציג מסמן כיוון (i18n.mark_direction).


from utils.shared.i18n import t
from utils.shared.script_metadata import get_script_metadata
from utils.shared.state import state


def _write_script(tmp_path, name_he):
    path = tmp_path / "fake_script.py"
    path.write_text(
        f"# Name: {name_he}\n"
        "# Name (EN): Fake Script\n"
        "# Description: תיאור כלשהו\n"
        "# Description (EN): Some description\n"
        "# Safety: read-only\n",
        encoding="utf-8",
    )
    return str(path)


def test_get_script_metadata_returns_raw_unreversed_name(tmp_path, monkeypatch):
    monkeypatch.setattr(state, "language", "he")
    path = _write_script(tmp_path, "זיהוי וחיתוך קליפים אוטומטי")

    metadata = get_script_metadata(path)

    assert metadata["name"] == "זיהוי וחיתוך קליפים אוטומטי"  # לא הפוך


def test_name_embedded_in_mixed_title_stays_in_correct_order(tmp_path, monkeypatch):
    # בדיוק התרחיש שהיה שבור: כותרת שמשלבת את השם עם שם קובץ (טקסט לועזי)
    monkeypatch.setattr(state, "language", "he")
    path = _write_script(tmp_path, "זיהוי וחיתוך קליפים אוטומטי")
    metadata = get_script_metadata(path)

    title = t("סקריפט: {name} ({filename})", name=metadata["name"], filename="story_cutter.py")

    assert title == "סקריפט: זיהוי וחיתוך קליפים אוטומטי (story_cutter.py)"


def test_the_name_and_description_follow_the_interface_language(tmp_path, monkeypatch):
    from utils.shared import ui_catalog
    monkeypatch.setattr(ui_catalog, "_strings", lambda code: {"Fake Script": "Script falso"} if code == "es" else {})
    path = _write_script(tmp_path, "סקריפט")
    monkeypatch.setattr(state, "language", "es")
    assert get_script_metadata(path)["name"] == "Script falso"
    assert get_script_metadata(path)["description"] == "Some description"      # אין תרגום - אנגלית


def test_the_shorts_publisher_has_a_general_name_in_both_languages(monkeypatch):
    """30.10.2026 (לפני ההפצה): בלי Rocket ובלי 4K - הוא מרנדר כל משחק, ובהתקנה חדשה ברזולוציית המקור."""
    import json
    import os

    from tests import PROJECT_ROOT
    path = os.path.join(PROJECT_ROOT, "my_scripts", "video", "rocket_shorts_publisher.py")
    for language, expected in (("he", "🎬 פרסום Shorts"), ("en", "🎬 Shorts Publisher")):
        monkeypatch.setattr(state, "language", language)
        assert get_script_metadata(path)["name"] == expected
    with open(os.path.join(PROJECT_ROOT, "src", "entrypoints", "web", "i18n", "en.json"), encoding="utf-8") as f:
        assert json.load(f)["exact"]["פרסום Shorts"] == "Shorts Publisher"   # הדף מתרגם את השם העברי באנגלית
