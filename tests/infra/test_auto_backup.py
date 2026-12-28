# tests/infra/test_auto_backup.py
#
# 28.12.2026 (2.5): הגיבוי היומי שרץ גם מהסטודיו (utils/shared/auto_backup.py): פעם ביום, תהליך אחד בכל רגע, קובץ שנבדק לפני
# שהוא נחשב גיבוי, ושחזור ששומר קודם את המצב הנוכחי.
import datetime
import json
import os
import sqlite3
import time
import zipfile
from contextlib import closing

import pytest

from utils.shared import auto_backup as ab
from utils.shared import data_paths


@pytest.fixture
def data(tmp_path):
    folder = tmp_path / "data"
    folder.mkdir()
    (folder / "config.json").write_text('{"v": 1}', encoding="utf-8")
    (folder / data_paths.WEB_TOKEN).write_text("secret-token", encoding="utf-8")
    (folder / data_paths.PAIRED_DEVICES).write_text("[]", encoding="utf-8")
    (folder / "cache").mkdir()
    (folder / "cache" / "big.bin").write_bytes(b"x")
    (folder / "editor_projects").mkdir()
    (folder / "editor_projects" / "cache.json").write_text("project", encoding="utf-8")
    _rows(folder, ["before"])
    return folder


def _rows(folder, values):
    with closing(sqlite3.connect(folder / data_paths.BOT_DB)) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS t (v TEXT)")
        conn.execute("DELETE FROM t")
        conn.executemany("INSERT INTO t VALUES (?)", [(v,) for v in values])


def _read_rows(path):
    with closing(sqlite3.connect(path)) as conn:
        return [r[0] for r in conn.execute("SELECT v FROM t")]


def test_it_runs_once_a_day_and_leaves_login_files_and_cache_out(data):
    assert ab.run_if_due(str(data)) == {"ok": True, "error": None, "skipped": []}
    assert ab.run_if_due(str(data)) is None
    folder, today = data / "backups", datetime.date.today().isoformat()
    assert sorted(os.listdir(folder)) == [f"clipforge_data_{today}.db", f"data_snapshot_{today}.zip"]
    with zipfile.ZipFile(folder / f"data_snapshot_{today}.zip") as zf:
        names = {n.replace("\\", "/") for n in zf.namelist()}
    assert names == {"config.json", "editor_projects/cache.json"}
    state = json.loads((data / data_paths.BACKUP_STATE).read_text(encoding="utf-8"))
    state["last_ok"] = "2020-01-01T10:00:00"
    (data / data_paths.BACKUP_STATE).write_text(json.dumps(state), encoding="utf-8")
    assert ab.run_if_due(str(data))["ok"] is True


def test_turned_off_it_does_nothing_by_itself_but_works_on_request(data):
    ab.save_settings(False, "", str(data))
    assert ab.run_if_due(str(data)) is None and not (data / "backups").exists()
    assert ab.run_now(str(data))["ok"] is True


def test_a_folder_that_is_gone_is_an_error_and_nothing_is_written_elsewhere(data, tmp_path):
    drive = tmp_path / "drive"
    drive.mkdir()
    ab.save_settings(True, str(drive), str(data))
    drive.rmdir()
    result = ab.run_if_due(str(data))
    assert result["ok"] is False and str(drive) in result["error"]
    assert not (data / "backups").exists() and not drive.exists()
    assert ab.run_if_due(str(data)) is None, "ניסיון חוזר רק אחרי שעה"
    drive.mkdir()
    assert ab.run_now(str(data))["ok"] is True and len(os.listdir(drive)) == 2
    with pytest.raises(ab.BackupError):
        ab.save_settings(True, str(tmp_path / "nope"), str(data))


def test_a_folder_inside_the_data_folder_does_not_back_up_itself(data):
    chosen = data / "my backups"
    chosen.mkdir()
    ab.save_settings(True, str(chosen), str(data))
    ab.run_now(str(data))
    ab.run_now(str(data))
    with zipfile.ZipFile(next(chosen.glob("*.zip"))) as zf:
        assert not [n for n in zf.namelist() if "my backups" in n]


def test_only_one_process_backs_up_and_a_dead_one_does_not_block(data):
    path = data / data_paths.BACKUP_STATE
    path.write_text(json.dumps({"running_pid": os.getpid(), "running_since": time.time()}), encoding="utf-8")
    assert ab.run_now(str(data))["ok"] is None and not (data / "backups").exists()
    path.write_text(json.dumps({"running_pid": 2 ** 31 - 5, "running_since": time.time()}), encoding="utf-8")
    assert ab.run_now(str(data))["ok"] is True


def test_a_damaged_result_never_replaces_a_good_backup(data, monkeypatch):
    ab.run_now(str(data))
    good = next((data / "backups").glob("*.db")).read_bytes()
    monkeypatch.setattr(ab, "_copy_db", lambda src, dest: open(dest, "wb").write(b"SQLite format 3\0" + b"junk" * 500))
    result = ab.run_now(str(data))
    assert result["ok"] is False and "פגום" in result["error"]
    assert next((data / "backups").glob("*.db")).read_bytes() == good
    assert not list((data / "backups").glob("*.tmp"))


def test_trimming_leaves_files_without_a_date_in_their_name(tmp_path):
    for i in range(1, 12):
        (tmp_path / f"data_snapshot_2020-01-{i:02d}.zip").write_bytes(b"x")
    (tmp_path / "data_snapshot_keep me.zip").write_bytes(b"mine")
    ab._trim(str(tmp_path), "data_snapshot", ".zip", 7)
    assert (tmp_path / "data_snapshot_keep me.zip").exists() and len(os.listdir(tmp_path)) == 8


def test_restore_brings_everything_back_and_can_be_undone(data):
    ab.run_now(str(data))
    (data / "config.json").write_text('{"v": 2}', encoding="utf-8")
    (data / data_paths.WEB_TOKEN).write_text("newer-token", encoding="utf-8")
    (data / "added_later.json").write_text("{}", encoding="utf-8")
    _rows(data, ["after"])
    backup = ab.list_backups(str(data))[0]
    assert backup["settings"] and backup["database"] and not backup["before_restore"]
    with closing(sqlite3.connect(data / data_paths.BOT_DB)) as open_elsewhere:   # הבוט פתוח על ה-DB
        open_elsewhere.execute("SELECT * FROM t").fetchall()
        result = ab.restore(backup["id"], str(data))
        assert [r[0] for r in open_elsewhere.execute("SELECT v FROM t")] == ["before"]
    assert (data / "config.json").read_text(encoding="utf-8") == '{"v": 1}'
    assert (data / "added_later.json").exists() and (data / data_paths.WEB_TOKEN).read_text(encoding="utf-8") == "newer-token"
    undo = next(b for b in ab.list_backups(str(data)) if b["before_restore"])
    assert undo["id"] == result["before_restore"]
    ab.restore(undo["id"], str(data))
    assert (data / "config.json").read_text(encoding="utf-8") == '{"v": 2}' and _read_rows(data / data_paths.BOT_DB) == ["after"]


def test_a_bad_backup_is_refused_before_anything_changes(data):
    ab.run_now(str(data))
    backup = ab.list_backups(str(data))[0]["id"]
    snapshot = next((data / "backups").glob("*.zip"))
    good = snapshot.read_bytes()
    (data / "config.json").write_text('{"v": 2}', encoding="utf-8")
    snapshot.write_bytes(good[:len(good) // 2])
    with pytest.raises(ab.BackupError):
        ab.restore(backup, str(data))
    with zipfile.ZipFile(snapshot, "w") as zf:
        zf.writestr("../outside.txt", "x")
    with pytest.raises(ab.BackupError):
        ab.restore(backup, str(data))
    for bad in ("", "nope", "../../etc", "2020-01-01", "before_restore/../2020-01-01"):
        with pytest.raises(ab.BackupError):
            ab.restore(bad, str(data))
    assert (data / "config.json").read_text(encoding="utf-8") == '{"v": 2}'
    assert not (data.parent / "outside.txt").exists() and not (data / "backups" / ab.BEFORE_RESTORE).exists()


def test_the_bot_and_the_studio_both_start_it():
    import inspect

    from cogs import scheduler_cog
    from entrypoints import web_app
    from entrypoints.web import run_lifecycle
    assert "auto_backup.run_if_due" in inspect.getsource(scheduler_cog.SchedulerCog.daily_maintenance.coro)
    assert "auto_backup.run_if_due" in inspect.getsource(run_lifecycle._run_backup_loop)
    assert "target=_run_backup_loop" in inspect.getsource(web_app)
