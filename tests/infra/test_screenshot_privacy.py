"""dev/make_screenshots.py saves only pictures without the temporary folder or the Windows user name (2.5.0 published one)."""
import importlib.util
import os

import pytest

from tests import PROJECT_ROOT

_spec = importlib.util.spec_from_file_location("make_screenshots", os.path.join(PROJECT_ROOT, "dev", "make_screenshots.py"))
shots = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(shots)
FOLDER = "D:/temporary/clipforge_screens"


class Page:
    """A page that shows the path again right after it was hidden, as the settings screen did."""

    def __init__(self, late_loads):
        self.late_loads, self.pictures = late_loads, 0

    def evaluate(self, script, _needles):
        if script == shots.MASK:
            return []
        return [FOLDER] if self.pictures <= self.late_loads else []

    def screenshot(self):
        self.pictures += 1
        return f"picture {self.pictures}".encode()


def test_a_path_that_loads_after_it_was_hidden_is_not_saved(tmp_path):
    out = tmp_path / "encoders.png"
    shots.save_picture(Page(late_loads=2), str(out), FOLDER, user="someone")
    assert out.read_bytes() == b"picture 3"


def test_no_picture_is_saved_when_the_path_stays(tmp_path):
    out = tmp_path / "encoders.png"
    with pytest.raises(RuntimeError, match="not saving"):
        shots.save_picture(Page(late_loads=99), str(out), FOLDER, user="someone")
    assert not out.exists()
