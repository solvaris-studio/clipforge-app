"""docs/readme/: a README for every language of the app. README.md (English) stays at the root, where GitHub shows it."""
import os
import re

import pytest

from tests import PROJECT_ROOT
from utils.shared.ui_catalog import LANGUAGES

FOLDER = "docs/readme"
TRANSLATED = [lang.code for lang in LANGUAGES if lang.code != "en"]


def _path(code):
    return "README.md" if code == "en" else f"{FOLDER}/README.{code}.md"


def _read(relative):
    with open(os.path.join(PROJECT_ROOT, relative), encoding="utf-8") as f:
        return f.read()


def _anchors(text):
    """GitHub's heading ids."""
    return {re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-") for heading in re.findall(r"^#+ (.+)$", text, re.M)}


def _shape(text):
    """What a translation keeps: the headings, tables, lists, collapsible entries, code and pictures."""
    code = re.findall(r"(?<!`)`([^`\n]+)`(?!`)", text)
    return {
        "headings": re.findall(r"^(#+) ", text, re.M),
        "rows": len(re.findall(r"^\|", text, re.M)),
        "items": len(re.findall(r"^(?:- |\d+\. )", text, re.M)),
        "details": text.count("<details"),
        "code": sorted({c for c in code if not c.startswith("GEMINI_API_KEY=")}),
        "blocks": re.findall(r"```powershell\n.*?```", text, re.S),
        "pictures": [os.path.basename(p) for p in re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", text)],
    }


def test_there_is_one_readme_for_every_language_of_the_app():
    assert sorted(os.listdir(os.path.join(PROJECT_ROOT, FOLDER))) == sorted(f"README.{code}.md" for code in TRANSLATED)
    assert not [name for name in os.listdir(PROJECT_ROOT) if re.fullmatch(r"README\..+\.md", name)]


@pytest.mark.parametrize("code", TRANSLATED)
def test_a_translated_readme_says_everything_the_english_one_says(code):
    english, translated = _shape(_read("README.md")), _shape(_read(_path(code)))
    for part in english:
        assert translated[part] == english[part], part


@pytest.mark.parametrize("code", ["en", *TRANSLATED])
def test_the_links_of_a_readme_work(code):
    text = _read(_path(code))
    here = os.path.dirname(os.path.join(PROJECT_ROOT, _path(code)))
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        path, _, anchor = target.partition("#")
        if target.startswith("http") or target == "../../releases/latest":
            continue
        full = os.path.join(here, path) if path else os.path.join(PROJECT_ROOT, _path(code))
        assert os.path.isfile(full), target
        if anchor:
            with open(full, encoding="utf-8") as f:
                assert anchor in _anchors(f.read()), target


@pytest.mark.parametrize("code", ["en", *TRANSLATED])
def test_a_readme_links_to_all_the_other_languages(code):
    top = _read(_path(code)).split("\n# ClipForge", 1)[0]
    for lang in LANGUAGES:
        assert (f"**{lang.name}**" if lang.code == code else f"[{lang.name}](") in top, lang.code
