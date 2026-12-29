# בקשות שבורות מקבלות תשובה מוסברת, לא 500 ריק (web/request_body.py)
import os
import re
import sqlite3

import pytest
from fastapi.testclient import TestClient

from tests import PROJECT_ROOT
from tests.web_app_support import client, web_app

quiet = TestClient(web_app.app, headers=dict(client.headers), cookies=dict(client.cookies), raise_server_exceptions=False)
SAVE = "/api/video_editor_profiles"


@pytest.mark.parametrize("body", [b"", b"{", b"[1]", b'"text"', b"null", b"\xff", b'{"name": "\\ud800"}', b"[" * 200_000],
                         ids=["empty", "cut", "list", "text", "null", "bytes", "half a character", "too deep"])
def test_a_body_that_is_not_an_object_is_a_400_with_words(body):
    for path in (SAVE, "/api/clips/generate_tags"):
        resp = quiet.post(path, content=body, headers={"Content-Type": "application/json"})
        assert resp.status_code == 400 and resp.json()["error"]


def test_an_emoji_written_as_escapes_is_still_accepted():
    resp = quiet.post(SAVE, content=b'{"name": "\\ud83d\\ude00 ok", "settings": "text"}')
    assert resp.status_code == 400 and "ההגדרות" in resp.json()["error"]   # עבר את בדיקת הגוף, ונעצר על settings


def test_no_route_reads_the_body_by_itself():
    folder = os.path.join(PROJECT_ROOT, "src", "entrypoints", "web", "routes")
    for name in os.listdir(folder):
        if name.endswith(".py"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                assert not re.search(r"request\.json\(", f.read()), name


def test_huge_numbers_are_answered(monkeypatch):
    assert quiet.get("/api/hardware_history?hours=99999999999").status_code == 200
    assert quiet.get("/api/clips_captured_by_day?days=99999999999").status_code == 200


@pytest.mark.parametrize("error, words", [
    (sqlite3.DatabaseError("file is not a database"), "מסד הנתונים פגום"),
    (sqlite3.OperationalError("database is locked"), "תפוס"),
    (sqlite3.OperationalError("no such table: x"), "ביומן"),
    (RuntimeError("secret detail"), "ביומן")])
def test_an_unhandled_error_is_explained_without_its_details(monkeypatch, error, words):
    def fail(*_args, **_kwargs):
        raise error
    monkeypatch.setattr(web_app.hardware_history, "get_recent_samples", fail)
    resp = quiet.get("/api/hardware_history")
    assert resp.status_code == 500 and words in resp.json()["error"] and "secret" not in resp.text


def test_wrong_inner_types_do_not_crash():
    from entrypoints.web import path_checks
    from utils.video import video_editor_profiles as profiles
    assert path_checks._validate_publishable_path(["x"]) is None
    assert path_checks._validate_backup_filename({"a": 1}) is None
    with pytest.raises(ValueError):
        profiles.set_default_profile(["x"])
    with pytest.raises(ValueError):
        profiles.save_profile("x", ["not settings"])
