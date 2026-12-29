# tests/bot/test_game_playtime.py
#
# בודק utils/media/game_playtime.py (item: personal stats dashboard's "hours played
# per game") - DB_PATH ממופתח ל-tmp_path בכל טסט (בדיוק כמו test_hardware_history.py)
# כדי לא לגעת ב-DB האמיתי של הפרויקט.
from utils.shared import db
import utils.media.game_playtime as game_playtime
from utils.media.game_playtime import get_playtime_summary, get_playtime_summary_for_year


def _played(game_key, seconds):
    game_playtime._ensure_table()
    with db.connect(game_playtime.DB_PATH) as conn:
        conn.execute("INSERT INTO game_playtime (game_key, total_seconds, last_played_at) VALUES (?, ?, '2026-01-01T10:00:00')", (game_key, seconds))


def test_get_playtime_summary_sorted_by_total_seconds_descending(tmp_path, monkeypatch):
    monkeypatch.setattr(game_playtime, "DB_PATH", str(tmp_path / "test.db"))

    _played("Green", 5)
    _played("Rocket League", 50)
    _played("Cyberpunk", 20)

    names = [name for name, _, _ in get_playtime_summary()]
    assert names == ["Rocket League", "GTA5 / FiveM", "Minecraft"]


def test_get_playtime_summary_translates_theme_keys_to_display_names(tmp_path, monkeypatch):
    monkeypatch.setattr(game_playtime, "DB_PATH", str(tmp_path / "test.db"))

    _played("Cyberpunk", 5)
    _played("Green", 5)
    _played("Rocket League", 5)

    names = {name for name, _, _ in get_playtime_summary()}
    assert names == {"GTA5 / FiveM", "Minecraft", "Rocket League"}


def test_get_playtime_summary_empty_when_nothing_recorded(tmp_path, monkeypatch):
    monkeypatch.setattr(game_playtime, "DB_PATH", str(tmp_path / "test.db"))

    assert get_playtime_summary() == []


def test_get_playtime_summary_falls_back_to_raw_key_for_unknown_game(tmp_path, monkeypatch):
    monkeypatch.setattr(game_playtime, "DB_PATH", str(tmp_path / "test.db"))

    _played("SomeFutureGame", 5)

    assert get_playtime_summary() == [("SomeFutureGame", 5, get_playtime_summary()[0][2])]


# --- game_playtime_daily / get_playtime_summary_for_year (item: annual "Wrapped" video) ---

def _insert_daily(db_path, game_key, day, seconds):
    with db.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS game_playtime_daily (game_key TEXT NOT NULL, day TEXT NOT NULL, "
            "seconds INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (game_key, day))"
        )
        conn.execute(
            "INSERT INTO game_playtime_daily (game_key, day, seconds) VALUES (?, ?, ?) "
            "ON CONFLICT(game_key, day) DO UPDATE SET seconds = seconds + excluded.seconds",
            (game_key, day, seconds),
        )


def test_get_playtime_summary_for_year_sums_only_matching_year(tmp_path, monkeypatch):
    monkeypatch.setattr(game_playtime, "DB_PATH", str(tmp_path / "test.db"))
    _insert_daily(str(tmp_path / "test.db"), "Rocket League", "2026-03-01", 100)
    _insert_daily(str(tmp_path / "test.db"), "Rocket League", "2026-06-15", 50)
    _insert_daily(str(tmp_path / "test.db"), "Rocket League", "2025-12-31", 999)  # שנה אחרת - לא נספר

    summary = get_playtime_summary_for_year(2026)

    assert summary == [("Rocket League", 150)]


def test_get_playtime_summary_for_year_empty_when_no_data(tmp_path, monkeypatch):
    monkeypatch.setattr(game_playtime, "DB_PATH", str(tmp_path / "test.db"))

    assert get_playtime_summary_for_year(2026) == []


def test_get_playtime_summary_for_year_sorted_descending_across_games(tmp_path, monkeypatch):
    monkeypatch.setattr(game_playtime, "DB_PATH", str(tmp_path / "test.db"))
    _insert_daily(str(tmp_path / "test.db"), "Green", "2026-01-01", 10)
    _insert_daily(str(tmp_path / "test.db"), "Rocket League", "2026-01-01", 500)

    names = [name for name, _ in get_playtime_summary_for_year(2026)]

    assert names == ["Rocket League", "Minecraft"]
