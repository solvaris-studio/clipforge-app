# tests/infra/test_no_desktop_app.py
#
# 2.5: האפליקציה השולחנית הוסרה (הדפדפן הוא הממשק היחיד). הקוד לא תלוי יותר ב-Tk, כדי שהחבילה והבדיקות לא יצטרכו אותו.
import re
from pathlib import Path

from tests import PROJECT_ROOT

_TK = re.compile(r"^\s*(?:import|from)\s+(?:tkinter|customtkinter|tkinterdnd2|ui(?:\.|\s))", re.MULTILINE)


def test_nothing_imports_tk_or_the_removed_app():
    root = Path(PROJECT_ROOT)
    files = [path for top in ("src", "my_scripts", "dev", "tests") for path in (root / top).rglob("*.py*") if path.suffix in (".py", ".pyw")]
    assert len(files) > 300
    assert [str(path.relative_to(root)) for path in files if _TK.search(path.read_text(encoding="utf-8"))] == []


def test_the_dependencies_do_not_bring_it_back():
    project = (Path(PROJECT_ROOT) / "pyproject.toml").read_text(encoding="utf-8").lower()
    lock = (Path(PROJECT_ROOT) / "uv.lock").read_text(encoding="utf-8").lower()
    for name in ("customtkinter", "tkinterdnd2"):
        assert name not in project and f'name = "{name}"' not in lock, name
