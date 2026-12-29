# tests/web/test_web_app_privacy.py
#
# 28.12.2026 (2.5): /api/video_editor/privacy_* (routes/privacy.py) - פנים, חיפוש מילים וערכות אזורים.
import pytest
from fastapi.testclient import TestClient

from entrypoints import web_app
from utils.media import privacy_blur, tesseract_locator
from utils.video import video_editor_profiles as vep

CHAT = {"x": 0.0, "y": 0.6, "w": 0.3, "h": 0.3}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(vep, "PROFILES_PATH", str(tmp_path / "profiles.json"))
    client = TestClient(web_app.app)
    client.cookies.set("web_app_token", web_app.ACCESS_TOKEN)
    return client


def _clip(folder, monkeypatch):
    (folder / "a.mp4").write_bytes(b"x")
    monkeypatch.setattr("entrypoints.web.routes.privacy.probe_video", lambda path: {"duration": 4.0, "width": 320, "height": 180})
    monkeypatch.setattr(privacy_blur, "shown_size", lambda path, w, h: (w, h, 4.0))
    return {"folder": str(folder), "file": "a.mp4"}


def test_sets_are_saved_listed_and_deleted(client, tmp_path):
    url = "/api/video_editor/privacy_sets"
    assert client.post(url, json={"name": " My  Game ", "regions": [{**CHAT, "start": 3}]}).json()["sets"] == {"My Game": [CHAT]}   # הזמן שייך לקליפ
    assert client.get(url).json()["sets"] == {"My Game": [CHAT]}
    assert client.post(url, json={"name": "", "regions": [CHAT]}).status_code == 400
    assert client.post(url, json={"name": "My Game", "regions": []}).json()["sets"] == {}


def test_a_damaged_sets_file_is_not_overwritten(client, tmp_path):
    (tmp_path / "privacy_sets.json").write_text("{broken", encoding="utf-8")
    assert client.post("/api/video_editor/privacy_sets", json={"name": "a", "regions": [CHAT]}).status_code == 500
    assert (tmp_path / "privacy_sets.json").read_text(encoding="utf-8") == "{broken"


def test_a_foreign_page_cannot_write(client):
    for url in ("privacy_sets", "privacy_words"):
        assert client.post(f"/api/video_editor/{url}", json={}, headers={"Origin": "https://evil.example"}).status_code == 403


def test_faces_come_back_as_the_area_that_will_be_hidden(client, tmp_path, monkeypatch):
    params = _clip(tmp_path, monkeypatch)
    monkeypatch.setattr(privacy_blur, "face_tracks", lambda *a, **k: [[(0.0, (0.4, 0.4, 0.2, 0.2)), (1.0, (0.4, 0.4, 0.2, 0.2))]])
    faces = client.get("/api/video_editor/privacy_faces", params=params).json()["faces"]
    assert faces == [[[0.0, 0.35, 0.35, 0.3, 0.3], [1.0, 0.35, 0.35, 0.3, 0.3]]]

    def broken(*a, **k):
        raise privacy_blur.PrivacyError("נכשל")
    monkeypatch.setattr(privacy_blur, "face_tracks", broken)
    assert client.get("/api/video_editor/privacy_faces", params=params).status_code == 422
    assert client.get("/api/video_editor/privacy_faces", params={**params, "file": "../a.mp4"}).status_code == 404


def test_words_need_tesseract(client, tmp_path, monkeypatch):
    body = {**_clip(tmp_path, monkeypatch), "words": ["name"]}
    monkeypatch.setattr(tesseract_locator, "is_tesseract_available", lambda: False)
    assert client.post("/api/video_editor/privacy_words", json=body).status_code == 409
    monkeypatch.setattr(tesseract_locator, "is_tesseract_available", lambda: True)
    monkeypatch.setattr(privacy_blur, "find_words", lambda path, words, *a, **k: [CHAT] if words == ["name"] else [])
    assert client.post("/api/video_editor/privacy_words", json=body).json() == {"regions": [CHAT]}
