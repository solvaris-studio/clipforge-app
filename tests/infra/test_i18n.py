# tests/infra/test_i18n.py


import pytest

from utils.shared import i18n
from utils.shared.i18n import mark_direction, t
from utils.shared.state import state


def test_hebrew_mode_returns_original_text(monkeypatch):
    monkeypatch.setattr(state, "language", "he")
    assert t("שלום") == "שלום"


def test_english_mode_uses_translation_dict(monkeypatch):
    monkeypatch.setattr(state, "language", "en")
    assert t("🚀 הסטודיו שלי") == "🚀 My Studio"


def test_english_mode_falls_back_to_original_when_untranslated(monkeypatch):
    monkeypatch.setattr(state, "language", "en")
    assert t("מחרוזת שלא קיימת במילון") == "מחרוזת שלא קיימת במילון"


def test_format_placeholder_substitution(monkeypatch):
    monkeypatch.setattr(state, "language", "en")
    assert t("CPU: {pct}%", pct=42) == "CPU: 42%"


def test_kwarg_named_text_does_not_crash():
    # רגרסיה: t()'s הפרמטר הראשון גם נקרא text - קריאה עם kwarg בשם text היה
    # קורס עם "t() got multiple values for argument 'text'" (gui_manager.pyw's
    # update_led_indicator). text/ עכשיו positional-only מונע את ההתנגשות.
    result = t("status: {text}", text="hello")
    assert "hello" in result


@pytest.fixture
def marks(monkeypatch):
    monkeypatch.setattr(i18n, "_marks_on", True)


@pytest.mark.parametrize("language", ["he", "ar"])
def test_the_desktop_app_marks_the_direction_and_keeps_the_word_order(monkeypatch, marks, language):
    # 2.5: קודם סדר המילים נהפך כאן, ורוב הכותרות (Segoe UI) הוצגו הפוך
    monkeypatch.setattr(state, "language", language)
    assert mark_direction("זיהוי וחיתוך קליפים") == "\u202bזיהוי וחיתוך קליפים\u202c"
    assert mark_direction("فتح Shorts!\n\nنعم") == "\u202bفتح Shorts!\u202c\n\n\u202bنعم\u202c"
    assert [mark_direction(text) for text in ("CPU: 45%", "", None)] == ["CPU: 45%", "", None]


def test_no_mark_in_a_left_to_right_language(monkeypatch, marks):
    monkeypatch.setattr(state, "language", "ru")
    assert mark_direction("Детектор дежавю") == "Детектор дежавю"
    assert mark_direction("קובץ.mp4") == "קובץ.mp4"


def test_the_server_and_the_scripts_get_the_text_without_marks(monkeypatch):
    monkeypatch.setattr(state, "language", "he")
    assert i18n._marks_on is False and t("זיהוי וחיתוך קליפים") == "זיהוי וחיתוך קליפים"
