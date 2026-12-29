# מסד נתונים פגום מתוקן בהפעלה (utils/shared/db_recovery.py)
import os
import sqlite3
from contextlib import closing

import pytest

from utils.shared import auto_backup, data_paths, db, db_recovery, db_schema, notification_log


@pytest.fixture
def data(tmp_path):
    folder = str(tmp_path / "data")
    path = data_paths.path(data_paths.BOT_DB, folder)
    os.makedirs(os.path.dirname(path))
    with closing(db.connect(path)) as conn:
        db_schema.ensure(conn)
    return folder, path


def _titles(path):
    return [row["title"] for row in notification_log.recent(path=path)]


def _break(path):
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    with open(path, "r+b") as f:
        f.write(b"\x00garbage" * 2000)


def test_a_damaged_database_is_replaced_by_the_last_backup_and_kept(data):
    folder, path = data
    notification_log.add("x", "before", path=path)
    assert auto_backup.run_now(folder)["ok"]
    notification_log.add("x", "after", path=path)
    _break(path)
    assert db_recovery.is_damaged(path)

    result = db_recovery.repair_at_start(folder)

    assert result["restored"] and os.path.getsize(result["kept"]) > 0 and "damaged" in result["kept"]
    assert _titles(path) == ["מסד הנתונים היה פגום ותוקן", "before"]
    assert db_recovery.repair_at_start(folder) is None


def test_without_a_good_backup_a_new_database_starts(data):
    folder, path = data
    assert auto_backup.run_now(folder)["ok"]
    _break(auto_backup.database_file(auto_backup.list_backups(folder)[0]["id"], folder))
    _break(path)
    result = db_recovery.repair_at_start(folder)
    assert result["restored"] is None and os.path.isfile(result["kept"])
    assert _titles(path) == ["מסד הנתונים היה פגום ותוקן"]


def test_a_healthy_a_new_and_a_locked_database_are_left_alone(data, tmp_path):
    folder, path = data
    notification_log.add("x", "mine", path=path)
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        assert db_recovery.repair_at_start(folder) is None
    assert _titles(path) == ["mine"]
    assert db_recovery.repair_at_start(str(tmp_path / "nothing")) is None
    open(path, "wb").close()
    assert db_recovery.repair_at_start(folder) is None and os.path.exists(path)   # ריק ובלי גיבוי - התקנה חדשה


def test_a_database_another_program_holds_is_not_touched(data, capsys, monkeypatch):
    folder, path = data
    _break(path)

    def held(*_):
        raise PermissionError("in use")
    monkeypatch.setattr(db_recovery.os, "rename", held)
    assert db_recovery.repair_at_start(folder) is None
    assert os.path.exists(path) and "סגור את ClipForge" in capsys.readouterr().out


def test_restoring_a_backup_works_when_the_current_database_is_damaged(data):
    folder, path = data
    notification_log.add("x", "before", path=path)
    assert auto_backup.run_now(folder)["ok"]
    backup_id = auto_backup.list_backups(folder)[0]["id"]
    _break(path)
    assert auto_backup.restore(backup_id, folder)["database"]
    assert _titles(path) == ["before"]
    assert os.listdir(os.path.join(auto_backup.default_folder(folder), db_recovery.DAMAGED))
