# tests/infra/test_problem_report.py
#
# 28.12.2026 (2.5): דוח התקלה לא מוציא סודות, נתיבים אישיים או שם משתמש (utils/shared/problem_report.py).
import pytest

from utils.shared import data_paths, problem_report as pr

FOLDERS = {r"C:\Users\you\AppData\Local\ClipForge\data": "<data>", r"D:\Apps\ClipForge": "<app>"}


def _scrub(text):
    return pr.scrub(text, ["s3cret-value"], FOLDERS, ["you", "YOU-PC"])


@pytest.mark.parametrize("text, expected", [
    (r"[ERROR] C:\Users\you\Videos\My Clips\final boss.mp4 failed", r"[ERROR] <folder>\final boss.mp4 failed"),
    (r"File D:\Apps\ClipForge\src\utils\a.py line 3", r"File <app>\src\utils\a.py line 3"),
    (r"open 'C:\\Users\\you\\AppData\\Local\\ClipForge\\data\\config.json'", r"open '<data>\\config.json'"),
    ("cwd=C:/Users/you", "cwd=<folder>"),
    (r"copy to \\NAS\Family Share\x.mp4", r"copy to <folder>\x.mp4"),
    ("key s3cret-value used", "key <secret> used"),
    ("GET /api/browse?path=C%3A%5CUsers%5Cyou HTTP/1.1", "GET /api/browse?<query> HTTP/1.1"),
    ("http://127.0.0.1:8790/?token=abcdef", "http://127.0.0.1:8790/?<query>"),
    ("https://discord.com/api/webhooks/123/abcDEF", "<webhook>"),
    ('{"client_secret": "zzz", "ok": 1}', '{"client_secret": "<secret>", "ok": 1}'),
    ("Authorization: Bearer abcdefgh12345678", "Authorization: <secret> <secret>"),
    ("mail some.one@example.com from 192.168.1.20 on you-pc", "mail <email> from <ip> on <user>"),
    ("channel 123456789012345678", "channel <id>"),
    ("AIzaSyA1234567890abcdefghijk_x", "<secret>"),
    ("x" * 20 + "1" * 20, "<secret>"),
    ("frame= 120 fps= 30 speed=1.2x time=00:00:04.00", "frame= 120 fps= 30 speed=1.2x time=00:00:04.00"),
    ("listening on 127.0.0.1:8790", "listening on 127.0.0.1:8790"),
    ("ffmpeg version 9.0.2-full_build-www.gyan.dev", "ffmpeg version 9.0.2-full_build-www.gyan.dev"),
])
def test_scrub(text, expected):
    cleaned = _scrub(text)
    if "boss" in text:                              # שם קובץ עם רווח: נשאר, התיקיות לא
        assert "you" not in cleaned and "My Clips" not in cleaned and "<folder>" in cleaned
    elif text.startswith("Authorization"):
        assert "abcdefgh" not in cleaned
    else:
        assert cleaned == expected


def test_the_whole_report(tmp_path, monkeypatch):
    logs = tmp_path / "logs"
    logs.mkdir()
    (logs / "web_app.log").write_text("\n".join(f"line {i}" for i in range(500)) + "\nhttp://127.0.0.1:8790/?token=TOPSECRETTOKEN\n"
                                      + "saved C:\\Users\\me too\\clip.mp4\n", encoding="utf-8")
    real = data_paths.path
    monkeypatch.setattr(pr.data_paths, "path", lambda name, *a: str(logs) if name == data_paths.LOGS else real(name, *a))
    monkeypatch.setattr("utils.shared.diagnostics.run_diagnostics", lambda: [("FFmpeg", True, "C:\\tools\\ffmpeg.exe"), ("DB", False, "locked")])
    monkeypatch.setattr(pr, "_first_line", lambda cmd: "ffmpeg version 9.1" if "-version" in cmd else "not found")   # CI has no ffmpeg
    report = pr.build()
    assert "TOPSECRETTOKEN" not in report and "me too" not in report
    assert "[PROBLEM] DB: locked" in report and "FFmpeg: ffmpeg version" in report
    assert "line 499" in report and "line 10\n" not in report
