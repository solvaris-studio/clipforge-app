# tests/infra/test_state_config.py
#
# load_config() היה עושה d.get(key, default) בלי לבדוק טיפוס בכלל - config.json
# פגום (למשל ערך מספרי במקום bool) היה זולג בשקט לתוך state ורק מתגלה (או לא)
# עמוק בתוך קוד ה-GUI. עכשיו כל שדה עובר דרך CONFIG_SCHEMA (utils/shared/state.py)
# עם בדיקת טיפוס מפורשת וחזרה לברירת מחדל + הודעה ברורה כשהוא לא תקין.
import json


import pytest

from utils.shared.state import state


@pytest.fixture(autouse=True)
def _restore_state():
    # state הוא singleton משותף לכל קובצי הטסטים - load_config()/reset_to_defaults()
    # (בניגוד ל-monkeypatch.setattr) משנים אותו לצמיתות, אז כל טסט כאן משחזר את
    # המצב המקורי אחריו כדי לא לדלוף לטסטים אחרים בתהליך.
    snapshot = dict(state.__dict__)
    yield
    state.__dict__.clear()
    state.__dict__.update(snapshot)


def _write_config(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)


def test_wrong_type_field_falls_back_to_default(tmp_path, monkeypatch, capsys):
    config_path = tmp_path / "config.json"
    _write_config(config_path, {"night_active": "yes"})  # str, not bool
    monkeypatch.setattr("utils.shared.state.CONFIG_FILE", str(config_path))

    state.load_config()

    assert state.night_mode_active is False  # default, not the malformed "yes"
    assert "night_active" in capsys.readouterr().out


def test_a_config_from_before_2_5_loads_and_stays_as_it_is(tmp_path, monkeypatch):
    """עד 2.5 האפליקציה השולחנית שמרה כאן מפתחות משלה: הם לא נקראים ולא נמחקים."""
    config_path = tmp_path / "config.json"
    _write_config(config_path, {"night_active": True, "language": "en", "theme": "Pink", "theme_mode": "light", "ui_settings": {"rings": False}})
    before = config_path.read_bytes()
    monkeypatch.setattr("utils.shared.state.CONFIG_FILE", str(config_path))

    state.load_config()

    assert state.night_mode_active is True
    assert state.language == "en"
    assert config_path.read_bytes() == before


def test_an_unknown_language_falls_back_to_hebrew(tmp_path, monkeypatch, capsys):
    config_path = tmp_path / "config.json"
    _write_config(config_path, {"language": "xx"})
    monkeypatch.setattr("utils.shared.state.CONFIG_FILE", str(config_path))

    state.load_config()

    assert state.language == "he"
    assert "language" in capsys.readouterr().out


def test_reset_to_defaults_restores_the_schema_fields(monkeypatch):
    monkeypatch.setattr(state, "night_mode_active", True)
    monkeypatch.setattr(state, "language", "en")

    state.reset_to_defaults()

    assert state.night_mode_active is False
    assert state.language == "he"
