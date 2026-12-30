# tests/infra/test_readme_screenshots.py
#
# 30.10.2026 (ClipForge מתחיל באנגלית): README.md מציג את צילומי המסך באנגלית (docs/images/), ו-docs/readme/README.he.md את העבריים
# (docs/images/he/). כל תמונה שמופיעה קיימת, ושני ה-README מציגים את אותם מסכים - dev/make_screenshots.py מייצר אותם.
# 8.11.2026: שבעה מסכים - נוספו המצב הפשוט של הסטודיו ותמונת המיתוג (מסגרת מעוגלת, שם הקובץ וכתוביות שנשברות).
import os
import re

from tests import PROJECT_ROOT

SCREENS = {"home", "studio", "simple", "branding", "dataviz", "outputs", "notifications", "phone",
           "recording", "recording_console", "encoders", "packages", "shorts"}   # 17.11.2026: המסכים של 2.0
IMAGE = re.compile(r"!\[[^\]]*\]\((docs/images/[^)]+\.png)\)")


def _read(readme):
    """הטקסט, עם קישורים כאילו הקובץ יושב בשורש הריפו (30.12.2026: ה-README העברי עבר ל-docs/readme/)."""
    with open(os.path.join(PROJECT_ROOT, readme), encoding="utf-8") as f:
        text = f.read()
    return text.replace("](../../", "](").replace("](../", "](docs/") if readme.startswith("docs/") else text


def _images(readme):
    return IMAGE.findall(_read(readme))


def test_the_english_readme_shows_the_english_screenshots():
    images = _images("README.md")
    assert {os.path.splitext(os.path.basename(p))[0] for p in images} == SCREENS
    assert all(os.path.dirname(p) == "docs/images" and os.path.isfile(os.path.join(PROJECT_ROOT, p)) for p in images)


def test_the_hebrew_readme_shows_the_hebrew_screenshots():
    images = _images("docs/readme/README.he.md")
    assert {os.path.splitext(os.path.basename(p))[0] for p in images} == SCREENS
    assert all(os.path.dirname(p) == "docs/images/he" and os.path.isfile(os.path.join(PROJECT_ROOT, p)) for p in images)


# 30.10.2026 (הריפו הציבורי): בראש כל README שורת badges מ-shields.io ומתחתיה תמונת הפתיחה (dev/make_hero.py), וב"הסרטון הראשון" GIF ההדגמה (dev/make_demo_gif.py), כל אחד
# בשפה שלו. ה-badges של הגרסה וההורדות מצביעים על solvaris-studio/clipforge-app. ה-badge של CI בא מ-GitHub עצמו ולא מ-shields.io,
# ולכן הוא לא נספר כאן ונבדק בטסט נפרד, בסוף הקובץ.
def test_each_readme_opens_with_badges_and_its_picture_and_shows_the_demo_gif():
    for readme, gif in (("README.md", "docs/images/demo.gif"), ("docs/readme/README.he.md", "docs/images/he/demo.gif")):
        top = _read(readme).split("\n## ", 1)[0]
        hero = gif.replace("demo.gif", "hero.webp")
        assert f"]({hero})" in top and os.path.isfile(os.path.join(PROJECT_ROOT, hero)), readme
        assert f"]({gif})" in _read(readme) and os.path.isfile(os.path.join(PROJECT_ROOT, gif)), readme
        assert os.path.getsize(os.path.join(PROJECT_ROOT, gif)) < 8 * 1024 * 1024
        badges = re.findall(r"\[!\[[^\]]*\]\(https://img\.shields\.io/[^)]+\)\]\(([^)]+)\)", top)
        assert "https://github.com/solvaris-studio/clipforge-app/releases/latest" in badges and "LICENSE" in badges, readme
        shields = re.findall(r"https://img\.shields\.io/[^)\s]+", top)
        assert all("clipforge-app" in s for s in shields if "/github/" in s) and len(shields) == 5, readme
        assert not any("workflow" in s or "actions" in s for s in shields)
        assert top.index("img.shields.io") < top.index(hero)                               # ה-badges מעל התמונה


# 8.11.2026 (1.2.0): ב-Actions של הריפו הציבורי פועלים, ואתר התיעוד מתפרסם ממנו (pages.yml). בראש כל README קישור לאתר
# (הכתובת היא site_url ב-mkdocs.yml) ו-badge של ה-workflow "CI" על main, שמקשר לדף שלו. ה-badge חייב להצביע על workflow שקיים.
def test_each_readme_links_the_docs_site_and_shows_the_ci_badge():
    with open(os.path.join(PROJECT_ROOT, "mkdocs.yml"), encoding="utf-8") as f:
        site_url = re.search(r"^site_url:\s*(\S+)", f.read(), re.MULTILINE).group(1)
    with open(os.path.join(PROJECT_ROOT, ".github", "workflows", "ci.yml"), encoding="utf-8") as f:
        assert f.read().startswith("name: CI\n")
    workflow = "https://github.com/solvaris-studio/clipforge-app/actions/workflows/ci.yml"
    for readme in ("README.md", "docs/readme/README.he.md"):
        top = _read(readme).split("\n## ", 1)[0]
        assert f"]({site_url})" in top, readme
        assert f"[![CI]({workflow}/badge.svg?branch=main)]({workflow})" in top, readme


# 8.11.2026: בראש כל README ממורכז סמל ClipForge (docs/images/logo.svg - אותו עיצוב כמו assets/app_icon.png, בווקטור), וגם
# אתר התיעוד משתמש בו כלוגו וכ-favicon. ב-README האנגלי כל div ו-details נושאים markdown="1", כדי שאתר התיעוד (md_in_html)
# יעבד אותם; ב-GitHub התכונה הזו נעלמת בלי נזק. ושני ה-README מציגים את אותם 9 קטעים מתקפלים: 8 של "פתרון בעיות", ו"עוד צילומי מסך".
def test_each_readme_opens_with_the_logo_and_the_docs_site_uses_it():
    import xml.etree.ElementTree as ET

    logo = "docs/images/logo.svg"
    root = ET.parse(os.path.join(PROJECT_ROOT, logo)).getroot()
    assert root.get("viewBox") == "0 0 512 512" and root.get("width") == root.get("height")
    texts = {}
    for readme in ("README.md", "docs/readme/README.he.md"):
        texts[readme] = _read(readme)
        top = texts[readme].split("\n## ", 1)[0]
        assert top.index(f"]({logo})") < top.index("\n# ClipForge\n"), readme
        assert texts[readme].count("<details") == texts[readme].count("</details>") == 9, readme
    english_blocks = re.findall(r"<(?:div|details)\b[^>]*>", texts["README.md"])
    assert english_blocks and all('markdown="1"' in tag for tag in english_blocks)
    with open(os.path.join(PROJECT_ROOT, "mkdocs.yml"), encoding="utf-8") as f:
        mkdocs = f.read()
    assert "\n  logo: images/logo.svg\n" in mkdocs and "\n  favicon: images/logo.svg\n" in mkdocs
    assert "\n  - md_in_html\n" in mkdocs
