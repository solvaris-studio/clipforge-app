"""28.12.2026 (2.5): קלט מבחוץ - נתיבים, קבצים מיובאים וטקסט שנכנס ל-HTML. hypothesis מחפש את מה שלא חשבנו עליו."""
import glob
import os
import re

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from entrypoints import web_app  # noqa: F401 - קודם, כי ה-routes מיובאים מתוכו
from entrypoints.web.routes import player
from tests import PROJECT_ROOT
from utils.shared import path_safety

PIECES = st.sampled_from(["..", ".", "", "a", "clip.mp4", "data", "\\", "/", "C:", "\\\\?\\", "\\\\.\\", "CON", "x:$DATA", " ", "..\\..", "%2e%2e",
                          "\x00", "שלום"])
paths = st.one_of(st.text(max_size=30), st.lists(PIECES, max_size=6).map("\\".join), st.lists(PIECES, max_size=6).map("/".join))


@settings(deadline=None)      # Windows מחפש שם כמו \\\\CON ברשת, וזה לוקח שניות בפעם הראשונה
@given(paths)
def test_a_joined_path_counts_as_inside_only_when_it_really_is(text):
    root = os.path.join(PROJECT_ROOT, "tests")
    try:
        inside = path_safety.is_within(os.path.join(root, text), root)
    except ValueError:      # תו NUL: ה-routes בודקים isfile/isdir קודם
        return
    try:
        real = os.path.normcase(os.path.realpath(os.path.join(root, text))).replace("\\\\?\\", "")
    except OSError:         # שם התקן (\\?\\CON\\) - לא קובץ בתיקייה
        assert not inside
        return
    assert inside == (real == os.path.normcase(root) or real.startswith(os.path.normcase(root) + os.sep))


@settings(deadline=None)
@given(paths)
def test_a_secret_file_is_recognised_behind_any_folder(text):
    assert path_safety.is_secret_name("C:/some folder/" + "".join(c for c in text if c.isalnum()) + "/youtube_token.json")
    path_safety.is_secret_name(text)      # לא נופל על שום טקסט


@settings(deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
@given(paths)
def test_the_source_player_never_leaves_the_chosen_folder(tmp_path, text):
    folder = tmp_path / "clips"
    folder.mkdir(exist_ok=True)
    (folder / "clip.mp4").write_bytes(b"x")
    (tmp_path / "outside.mp4").write_bytes(b"x")
    for name in (text, text + ".mp4", "..\\" + text, text + "\\..\\..\\outside.mp4"):
        found = player._source_path(str(folder), name)
        assert found is None or path_safety.is_within(found, str(folder))


@given(st.binary(max_size=200))
@settings(deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture])
def test_a_broken_table_file_is_a_clear_error_and_not_a_crash(tmp_path, raw):
    from dataviz.config import ConfigError
    from dataviz.sources import read_raw
    path = tmp_path / "data.csv"
    path.write_bytes(raw)
    try:
        read_raw({"path": "data.csv"}, str(tmp_path))
    except (ConfigError, ValueError):
        pass


SCRIPTS = sorted(glob.glob(os.path.join(PROJECT_ROOT, "src", "entrypoints", "web", "frontend", "js", "*.js")))
_HTML_WRITE = re.compile(r"(?:innerHTML\s*\+?=|insertAdjacentHTML\([^,]+,)\s*(`[^`]*`|[^;`]*;)")


@pytest.mark.parametrize("path", SCRIPTS, ids=os.path.basename)
def test_every_value_written_as_html_goes_through_uiescape(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    for match in _HTML_WRITE.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        for value in re.findall(r"\$\{([^}]*)\}", match.group(1)):
            assert value.strip().startswith("uiEscape("), f"{os.path.basename(path)}:{line}: {value}"


def test_a_device_name_is_refused_and_does_not_raise():
    assert not path_safety.is_within("\\\\?\\CON\\", PROJECT_ROOT)
    assert not path_safety.is_inside_protected("\\\\?\\CON\\", PROJECT_ROOT)
