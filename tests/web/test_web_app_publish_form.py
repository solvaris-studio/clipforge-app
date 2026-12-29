# tests/web/test_web_app_publish_form.py
#
# 28.12.2026 (2.5): טופס הפרסום - הטקסט הסופי והמונה של כל פלטפורמה (utils/bot/publish_form.py), וה-routes שלו
# (routes/publish.py). בלי העלאה אמיתית ובלי Gemini.
import os
import subprocess
from unittest.mock import MagicMock

import pytest
from PIL import Image

import utils.media.ffprobe_cache as fc
from tests.web_app_support import client, web_app
from tests.media_support import needs_ffmpeg
from utils.bot import discord_outbox, platforms, publish_form
from utils.shared.ffmpeg_locator import get_ffmpeg_exe


class _ImmediateThread:
    def __init__(self, target=None, daemon=None, **_):
        self.target = target

    def start(self):
        self.target()


@pytest.fixture
def clip(tmp_path, monkeypatch):
    monkeypatch.setattr(web_app, "CLIPS_DIR", str(tmp_path / "clips"))
    monkeypatch.setattr(web_app, "WORKSPACE_DIR", str(tmp_path / "ws"))
    monkeypatch.setattr(fc, "probe_video", lambda p: {"width": 1080, "height": 1920, "duration": 12})
    (tmp_path / "clips").mkdir()
    path = tmp_path / "clips" / "goal.mp4"
    path.write_bytes(b"v")
    return path


@pytest.fixture
def uploads(monkeypatch):
    """העלאה ליוטיוב שרק נרשמת"""
    seen = {"thumbnails": []}
    with web_app._youtube_upload_lock:
        web_app._youtube_upload_state.update({"in_progress": False, "percent": 0, "success": None, "video_id": None, "error": None})
    monkeypatch.setattr(web_app.youtube_uploader, "is_configured", lambda: True)
    monkeypatch.setattr(web_app.youtube_uploader, "upload_video", lambda path, **k: seen.update(k) or "vid-1")
    monkeypatch.setattr(web_app.youtube_uploader, "set_thumbnail",
                        lambda vid, image: seen["thumbnails"].append((vid, Image.open(image).size, os.path.getsize(image))))
    monkeypatch.setattr(web_app.youtube_publish_log, "record_upload", lambda *a, **k: None)
    monkeypatch.setattr(web_app, "_generate_and_record_thumbnail_candidates", lambda *a: None)
    monkeypatch.setattr(web_app.threading, "Thread", _ImmediateThread)
    seen["seo"] = MagicMock(side_effect=AssertionError("הטופס מולא - אסור לשאול את Gemini"))
    monkeypatch.setattr(web_app, "generate_seo_with_sheet", seen["seo"])
    return seen


def test_tags_are_read_from_a_list_or_from_text():
    assert publish_form.tag_list("#goal, RL  Goal\nsave") == ["goal", "RL", "save"]
    assert publish_form.tag_list(["Rocket League", "#rocket league", ""]) == ["Rocket League"]
    assert publish_form.tag_list(None) == [] and publish_form.tag_list({"a": 1}) == []


def test_youtube_fields_stay_inside_youtubes_limits():
    fields = publish_form.youtube_fields("<b> " + "א" * 150, "תיאור", ["a" * 60 + str(i) for i in range(20)])
    assert "<" not in fields["title"] and len(fields["title"]) == 100
    assert len(",".join(fields["tags"])) <= publish_form.YOUTUBE_TAGS_LIMIT < len(",".join([*fields["tags"], "a" * 61]))
    assert fields["description"].startswith("תיאור\n\n#aaa")


@pytest.mark.parametrize("platform_id", ["tiktok", "reels", "twitch", "discord"])
def test_the_counter_goes_over_exactly_when_the_text_is_shortened(platform_id):
    platform = platforms.PLATFORMS[platform_id]
    limit = publish_form.usage(platform, "", "", [])["limit"]
    full = publish_form.usage(platform, "גול", "x", ["RL"])
    room = limit - full["used"] + 1
    fits, over = "x" * room, "x" * (room + 1)
    assert publish_form.usage(platform, "גול", fits, ["RL"])["used"] == limit
    assert publish_form.usage(platform, "גול", over, ["RL"])["used"] == limit + 1
    from utils.bot import upload_package
    capped = platform._replace(caption_limit=limit)
    assert fits in upload_package.caption(capped, "גול", fits, ["RL"])["caption"]
    assert over not in upload_package.caption(capped, "גול", over, ["RL"])["caption"]


def test_check_counts_bytes_for_youtube_and_warns_about_the_file(clip):
    data = client.post("/api/publish/check", json={"path": str(clip), "title": "גול", "description": "אבג", "tags": ""}).json()
    rows = {row["id"]: row for row in data["platforms"]}
    assert list(rows) == ["shorts", "tiktok", "reels", "twitch", "kick", "discord"]       # אנכי וקצר: Shorts במקום YouTube
    assert rows["shorts"]["bytes"] and rows["shorts"]["used"] == len("אבג\n\n#Shorts".encode()) and rows["shorts"]["title_used"] == 3
    assert rows["tiktok"]["used"] == len("גול\n\nאבג") and rows["tiktok"]["title_limit"] == 0
    assert rows["tiktok"]["warnings"] == [] and "אופקי" in rows["twitch"]["warnings"][0]


def test_the_form_routes_check_the_path_and_the_origin(clip, tmp_path):
    outside = tmp_path / "x.mp4"
    outside.write_bytes(b"v")
    for url in ("/api/publish/check", "/api/publish/suggest"):
        assert client.post(url, json={"path": str(outside)}).status_code == 400
        assert client.post(url, json={"path": str(clip)}, headers={"origin": "https://evil.example.com"}).status_code == 403


def test_suggest_returns_the_text_as_fields(clip, monkeypatch):
    monkeypatch.setattr(web_app, "generate_seo_with_sheet", lambda p: {
        "title": "גול", "description": "ד", "hashtags": ["#RL", "#goal"], "source": "ai"})
    assert client.post("/api/publish/suggest", json={"path": str(clip)}).json() == {
        "title": "גול", "description": "ד", "tags": ["RL", "goal"], "source": "ai"}


def test_the_youtube_upload_uses_the_forms_text(clip, uploads):
    resp = client.post("/api/clips/youtube_export", json={"path": str(clip), "title": "הגול", "description": "ד", "tags": "RL, goal"})
    assert resp.status_code == 200 and not uploads["seo"].called
    assert (uploads["title"], uploads["tags"]) == ("הגול", ["RL", "goal"])
    assert uploads["description"].startswith("ד\n\n#RL #goal") and uploads["privacy_status"] == "private"
    assert uploads["thumbnails"] == []


def test_a_form_without_a_title_uploads_under_the_file_name(clip, uploads):
    client.post("/api/clips/youtube_export", json={"path": str(clip), "description": "רק תיאור"})
    assert uploads["title"] == "goal"


def test_discord_gets_the_forms_text(clip, monkeypatch):
    sent = []
    monkeypatch.setattr(discord_outbox, "enqueue", lambda path, message="": sent.append(message) or 1)
    monkeypatch.setattr(discord_outbox, "get_channel", lambda: 5)
    client.post("/api/publish/discord", json={"path": str(clip), "title": "גול", "description": "x" * 3000, "tags": "RL"})
    client.post("/api/publish/discord", json={"path": str(clip)})
    assert sent[0].startswith("גול\n\nxxx") and sent[0].endswith("…\n\n#RL") and len(sent[0]) == publish_form.DISCORD_LIMIT
    assert sent[1] == ""


@pytest.fixture
def real_clip(clip):
    subprocess.run([get_ffmpeg_exe(), "-y", "-v", "error", "-f", "lavfi", "-i", "color=red:s=1920x1080:r=10:d=1", "-f", "lavfi", "-i",
                    "color=blue:s=1920x1080:r=10:d=1", "-filter_complex", "[0][1]concat", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(clip)], check=True, timeout=60)
    return clip


@needs_ffmpeg
def test_the_chosen_frame_is_the_thumbnail_everywhere(real_clip, uploads):
    data = client.post("/api/publish/package", json={"path": str(real_clip), "platform": "tiktok", "thumbnail_at": 1.5}).json()
    with Image.open(data["thumbnail"]) as image:
        red, _, blue = image.convert("RGB").getpixel((100, 100))
        assert image.size == (1280, 720) and blue > 200 > 60 > red
    client.post("/api/clips/youtube_export", json={"path": str(real_clip), "title": "ג", "thumbnail_at": 1.5})
    assert [(vid, size) for vid, size, _ in uploads["thumbnails"]] == [("vid-1", (1280, 720))]


@needs_ffmpeg
def test_a_refused_thumbnail_does_not_fail_the_upload(real_clip, uploads, monkeypatch):
    monkeypatch.setattr(web_app.youtube_uploader, "set_thumbnail", MagicMock(side_effect=RuntimeError("403")))
    client.post("/api/clips/youtube_export", json={"path": str(real_clip), "title": "ג", "thumbnail_at": 0})
    state = client.get("/api/clips/youtube_status").json()
    assert state["success"] is True and "התמונה הממוזערת לא" in state["warning"]


@pytest.mark.parametrize("value", [None, "", "x", -1, 1e9, "nan", [1]])
def test_a_bad_thumbnail_time_means_no_thumbnail(clip, value):
    data = client.post("/api/publish/package", json={"path": str(clip), "platform": "tiktok", "thumbnail_at": value}).json()
    assert data["ok"] is True and data["thumbnail"] is None


def test_every_file_warning_has_an_english_text():
    from tests.web.test_web_i18n_dynamic import HEBREW, _translator
    translator, warnings = _translator(), []
    for platform in platforms.PLATFORMS.values():
        for size in ((1080, 1920), (1920, 1080)):
            warnings += platforms.check(platform, {"width": size[0], "height": size[1], "duration": 99999}, 20 << 30)
    assert len({w.split(":")[0] for w in warnings}) > 10
    assert [w for w in warnings if HEBREW.search(translator.translate(w) or w)] == []
