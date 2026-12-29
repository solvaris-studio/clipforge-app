# tests/infra/test_i18n.py

from utils.shared.i18n import t
from utils.shared.state import state


def test_hebrew_mode_returns_original_text(monkeypatch):
    monkeypatch.setattr(state, "language", "he")
    assert t("שלום") == "שלום"


def test_english_mode_uses_translation_dict(monkeypatch):
    monkeypatch.setattr(state, "language", "en")
    assert t("מוגדר") == "Configured"


def test_english_mode_falls_back_to_original_when_untranslated(monkeypatch):
    monkeypatch.setattr(state, "language", "en")
    assert t("מחרוזת שלא קיימת במילון") == "מחרוזת שלא קיימת במילון"


def test_format_placeholder_substitution(monkeypatch):
    monkeypatch.setattr(state, "language", "en")
    assert t("{gb} GB פנויים", gb=42) == "42 GB free"


def test_kwarg_named_text_does_not_crash():
    # רגרסיה: t()'s הפרמטר הראשון גם נקרא text - קריאה עם kwarg בשם text היה
    # קורס עם "t() got multiple values for argument 'text'". text/ עכשיו positional-only מונע את ההתנגשות.
    result = t("status: {text}", text="hello")
    assert "hello" in result
