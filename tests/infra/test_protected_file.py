"""28.12.2026 (2.5): הטוקן של YouTube והעוגיות של TikTok מוצפנים בדיסק, עם מעבר אוטומטי ודרך חזרה."""
import json
import os

import pytest

from utils.shared import protected_file as pf

SECRET = '{"refresh_token": "1//very-secret", "note": "שלום"}'


@pytest.fixture(autouse=True)
def encrypted(monkeypatch):
    monkeypatch.delenv(pf.PLAIN_ENV, raising=False)


def test_the_file_on_disk_does_not_hold_the_secret(tmp_path):
    path = str(tmp_path / "token.json")
    pf.write_text(path, SECRET)
    raw = open(path, encoding="utf-8").read()
    assert "very-secret" not in raw and "refresh_token" not in raw
    assert pf.is_protected(path) and pf.read_text(path) == SECRET
    assert os.listdir(tmp_path) == ["token.json"]          # בלי קובץ זמני שנשאר


def test_a_plain_file_from_the_previous_version_is_encrypted_on_first_read(tmp_path):
    path = tmp_path / "token.json"
    path.write_text(SECRET, encoding="utf-8")
    assert pf.read_text(str(path)) == SECRET
    assert pf.is_protected(str(path)) and "very-secret" not in path.read_text(encoding="utf-8")


def test_the_way_back_leaves_a_plain_file(tmp_path, monkeypatch):
    path = tmp_path / "token.json"
    pf.write_text(str(path), SECRET)
    assert pf.unprotect(str(path)) is True and pf.unprotect(str(path)) is False
    assert path.read_text(encoding="utf-8") == SECRET
    pf.write_text(str(path), SECRET)
    monkeypatch.setenv(pf.PLAIN_ENV, "1")
    assert pf.read_text(str(path)) == SECRET and path.read_text(encoding="utf-8") == SECRET


def test_a_file_from_another_computer_fails_with_an_oserror_and_is_kept(tmp_path):
    path = tmp_path / "token.json"
    pf.write_text(str(path), SECRET)
    broken = json.loads(path.read_text(encoding="utf-8"))
    broken["data"] = broken["data"][:-40] + "A" * 40
    path.write_text(json.dumps(broken), encoding="utf-8")
    before = path.read_bytes()
    with pytest.raises(OSError):
        pf.read_text(str(path))
    assert path.read_bytes() == before


def test_the_plain_copy_for_an_outside_program_is_removed(tmp_path):
    path = tmp_path / "cookies.txt"
    path.write_bytes(b"# Netscape\n.tiktok.com\tTRUE\n")
    with pytest.raises(RuntimeError):
        with pf.plain_copy(str(path)) as copy:
            assert open(copy, "rb").read() == b"# Netscape\n.tiktok.com\tTRUE\n" and copy.endswith(".txt")
            raise RuntimeError("upload failed")
    assert not os.path.exists(copy) and pf.is_protected(str(path))
