# tests/gui/test_desktop_languages.py
#
# 2.5: האפליקציה השולחנית בכל שפות הממשק (utils/shared/i18n.py + web/i18n/<code>.json).
import ast
import glob
import os
import re

import pytest

from tests import PROJECT_ROOT
from ui.style_settings_tab import StyleSettingsTabComponent
from utils.shared import i18n, ui_catalog, ui_language
from utils.shared.state import state

HEBREW = re.compile("[\u0590-\u05ff]")
SOURCES = [*glob.glob(os.path.join(PROJECT_ROOT, "src", "ui", "*.py")), os.path.join(PROJECT_ROOT, "src", "entrypoints", "gui_manager.pyw"),
           os.path.join(PROJECT_ROOT, "src", "utils", "shared", "diagnostics.py")]
FIELDS = re.compile(r"\{[^}]*\}")


def _calls_of_t():
    for path in SOURCES:
        with open(path, encoding="utf-8") as f:
            for node in ast.walk(ast.parse(f.read())):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "t":
                    yield f"{os.path.basename(path)}:{node.lineno}", node.args[0]


def test_every_text_of_the_desktop_app_has_an_english_translation():
    """175 טקסטים הוצגו בעברית גם באנגלית, ברירת המחדל בהתקנה חדשה. t(f"...") לא מתורגם לעולם - המפתח משתנה עם הערך."""
    missing = [where for where, text in _calls_of_t()
               if isinstance(text, ast.JoinedStr) or (isinstance(text, ast.Constant) and HEBREW.search(text.value) and text.value not in i18n.TRANSLATIONS)]
    assert missing == []


def test_the_english_texts_keep_the_placeholders_and_have_no_hebrew():
    bad = [he for he, en in i18n.TRANSLATIONS.items() if HEBREW.search(en) or sorted(FIELDS.findall(he)) != sorted(FIELDS.findall(en))]
    assert bad == []


@pytest.mark.parametrize("code", [lang.code for lang in ui_catalog.LANGUAGES if lang.code not in ("he", "en")])
def test_a_formatted_text_survives_every_language(monkeypatch, code):
    monkeypatch.setattr(state, "language", code)
    for english in i18n.TRANSLATIONS.values():
        assert sorted(FIELDS.findall(ui_catalog.from_english(english, code))) == sorted(FIELDS.findall(english)), english
    text = i18n.t("{name}: {hours:.1f} שעות", name="Rocket", hours=2.345)
    assert text.startswith("Rocket: 2.3 ") and not HEBREW.search(text)
    assert not [text for text in map(i18n.t, i18n.field_help_english()) if HEBREW.search(text)]   # הגדרות הסטודיו


def test_the_icon_stays_and_the_text_is_shared_with_the_browser(monkeypatch):
    monkeypatch.setattr(ui_catalog, "_strings", lambda code: {"Settings": "Ajustes", "Start Bot 🚀": "Iniciar Bot 🚀"})
    assert ui_catalog.from_english("⚙️ Settings", "es") == "⚙️ Ajustes"
    assert ui_catalog.from_english("⬆️⬅️ Settings", "es") == "⬆️⬅️ Ajustes"
    assert ui_catalog.from_english("Start Bot 🚀", "es") == "Iniciar Bot 🚀"
    assert [ui_catalog.split_icon(text)[0] for text in ("2️⃣ Two", "(a) b", " · more", "[ERROR] x", "5 files", "Ñandú y")] == ["2️⃣ ", "", "", "", "", ""]


def test_the_two_lists_of_languages_agree():
    assert ui_language.LANGUAGES == tuple(lang.code for lang in ui_catalog.LANGUAGES)
    assert ui_language.RTL_LANGUAGES == tuple(lang.code for lang in ui_catalog.LANGUAGES if lang.dir == "rtl")


class _App:
    ui_settings = dict(state.ui_settings)
    messages: list = []

    def play_ui_sound(self):
        pass

    def log_message(self, category, message, icon=""):
        self.messages.append(message)


def test_the_language_menu_offers_every_language_and_saves_the_choice(shared_tk_root, monkeypatch):
    monkeypatch.setattr(state, "language", "de")
    saved = []
    monkeypatch.setattr(state, "save_config", lambda: saved.append(state.language))
    tab = StyleSettingsTabComponent(shared_tk_root, _App())
    try:
        assert tab.language_menu.get() == "Deutsch"
        assert tab.language_menu.cget("values") == [lang.name for lang in ui_catalog.available()]
        tab.language_menu.cget("command")("Português (Brasil)")
        assert saved == ["pt-BR"]
    finally:
        tab.destroy()


def test_a_widget_without_a_font_uses_one_that_has_hebrew_and_arabic(shared_tk_root):
    import customtkinter as ctk

    from ui.widgets import FONT_FAMILY
    label = ctk.CTkLabel(shared_tk_root, text="x")
    try:
        assert label.cget("font").cget("family") == FONT_FAMILY
    finally:
        label.destroy()
