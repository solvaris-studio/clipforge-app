# tests/web/test_web_app_languages_browser.py
#
# 28.12.2026 (2.5): מעבר בין שפות בדפדפן - ספרדית וערבית מקבצים זמניים: בורר, כיוון, טקסט שנוסף אחר כך, מעבר ישיר משפה
# לשפה, מה שלא תורגם באנגלית, וחזרה מדויקת לעברית.
import json
import shutil

import pytest

from utils.shared import ui_catalog

pytestmark = [pytest.mark.filterwarnings("ignore::DeprecationWarning")]
STATE = "() => [_uiLang, document.documentElement.lang, document.documentElement.dir]"
TAB = "() => document.querySelector('.tab-btn[data-tab=\"outputs\"]').textContent.trim()"


@pytest.fixture
def page_with_languages(editor_page, tmp_path, monkeypatch):
    shutil.copy(ui_catalog._file("en"), tmp_path)
    for code, word, filtered in (("es", "Resultados", "Filtro ($1)"), ("ar", "النواتج", "تصفية ($1)")):
        strings = {"Outputs": word, "Filter ($1)": filtered, "Speed:": f"{word}:"}
        (tmp_path / f"{code}.json").write_text(json.dumps({"strings": strings}), encoding="utf-8")
    monkeypatch.setattr(ui_catalog, "I18N_DIR", str(tmp_path))
    extra = [lang._asdict() for lang in ui_catalog.available() if lang.code in ("es", "ar")]
    editor_page.evaluate("(extra) => { UI_LANGUAGES.splice(2, UI_LANGUAGES.length, ...extra); document.querySelectorAll('[data-lang-opt]').forEach(b => b.remove()); _uiBuildLanguageMenu(); closeVeEditor(); }", extra)
    return editor_page


def test_switching_between_languages(page_with_languages):
    page = page_with_languages
    hebrew = page.evaluate(TAB)
    page.click("#themeToggle")
    assert page.evaluate("() => [...document.querySelectorAll('[data-lang-opt]')].map(b => b.dataset.langOpt)") == ["he", "en", "es", "ar"]
    page.click("[data-lang-opt='es']")
    page.wait_for_selector("[data-lang-opt='es'][aria-checked='true']")
    assert page.evaluate(STATE) == ["es", "es", "ltr"] and page.evaluate(TAB) == "📦 Resultados"
    assert page.inner_text("#uiLangNote").strip() == "Translated by AI. Found a mistake? Tell us"      # לא תורגם - אנגלית, לא עברית
    page.evaluate("() => { const el = document.createElement('p'); el.id = 'late'; el.textContent = '🔎 סינון (3)'; document.body.append(el); }")
    page.wait_for_function("() => document.getElementById('late').textContent.includes('Filtro (3)')")

    # שורה של כמה פקדים בסטודיו: התווית בשפה שנבחרה, לא באנגלית
    page.wait_for_function("""() => document.querySelector('.ve-composite-row[data-composite="speed"] > label').textContent.trim() === 'Resultados:'""")

    page.click("[data-lang-opt='ar']")                                                                 # ישר משפה לשפה
    page.wait_for_selector("[data-lang-opt='ar'][aria-checked='true']")
    assert page.evaluate(STATE) == ["ar", "ar", "rtl"] and page.evaluate(TAB) == "📦 النواتج"
    assert "تصفية (3)" in page.text_content("#late")

    page.click("[data-lang-opt='he']")
    page.wait_for_selector("[data-lang-opt='he'][aria-checked='true']")
    assert page.evaluate(STATE) == ["he", "he", "rtl"] and page.evaluate(TAB) == hebrew and page.query_selector("#uiLangNote") is None
    assert "סינון (3)" in page.text_content("#late") and not page.is_checked("#veEnglishToggle")


def test_a_new_install_opens_in_the_browsers_language(page_with_languages):
    pick = """(wanted) => { Object.defineProperty(navigator, 'languages', {value: wanted, configurable: true}); return _uiBrowserLanguage(); }"""
    page = page_with_languages
    assert [page.evaluate(pick, wanted) for wanted in (["es-MX", "en"], ["fr", "ar"], ["fr"], ["he-IL"], ["en-US", "es"])] == ["es", "ar", "en", "en", "en"]


def test_a_language_that_does_not_load_leaves_the_page_as_it_was(page_with_languages, monkeypatch):
    page = page_with_languages
    page.evaluate("() => UI_LANGUAGES.push({code: 'xx', name: 'X', dir: 'ltr', locale: 'en', machine: true})")
    page.evaluate("() => setUiLanguage('xx')")
    assert page.evaluate(STATE) == ["he", "he", "rtl"]
