# tests/infra/test_db_schema.py
#
# 28.12.2026 (2.5): המבנה של ה-DB במקום אחד (utils/shared/db_schema.py) - שדרוג של DB מגרסה קודמת בלי לאבד שורה, עותק לפני
# השדרוג, ושני תהליכים שמשדרגים יחד.
import asyncio
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import aiosqlite
import pytest

from tests import PROJECT_ROOT
from utils.shared import db, db_schema

# המבנה הראשון של כל טבלה שנוספה לה עמודה אחר כך, כמו שהוא קיים אצל משתמשים ותיקים
OLD = """
CREATE TABLE job_history (id INTEGER PRIMARY KEY AUTOINCREMENT, script_name TEXT, status TEXT, started_at TEXT, finished_at TEXT, duration_seconds REAL);
CREATE TABLE pending_approvals (id INTEGER PRIMARY KEY AUTOINCREMENT, video_path TEXT UNIQUE, status TEXT DEFAULT 'pending', channel_id INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, username TEXT, command TEXT, details TEXT, timestamp TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE discord_outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT NOT NULL, message TEXT DEFAULT '', channel_id INTEGER, status TEXT DEFAULT 'pending', attempts INTEGER DEFAULT 0, error TEXT, created_at TEXT, sent_at TEXT);
INSERT INTO job_history (script_name, status) VALUES ('a.py', 'success');
INSERT INTO audit_log (command) VALUES ('run');
INSERT INTO pending_approvals (video_path) VALUES ('clip.mp4');
"""


def _columns(conn, table):
    return [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]


@pytest.fixture
def old_db(tmp_path):
    path = tmp_path / "clipforge_data.db"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(OLD)
    return path


def test_a_change_to_the_tables_needs_a_new_version():
    """שינית את TABLES? העלה את VERSION ועדכן כאן - אחרת ה-DB של מי שכבר מעודכן לא יקבל את השינוי."""
    normal = json.dumps({name: re.sub(r"\s+", " ", sql) for name, sql in sorted(db_schema.TABLES.items())})
    assert (db_schema.VERSION, hashlib.sha256(normal.encode()).hexdigest()[:12]) == (1, "3bd026f8594d")


def test_an_old_database_is_upgraded_with_its_rows_after_a_copy(old_db):
    with closing(db.connect(str(old_db))) as conn:
        db_schema.ensure(conn)
        assert conn.execute("PRAGMA user_version").fetchone()[0] == db_schema.VERSION
        for name, columns in db_schema._expected().items():
            assert set(_columns(conn, name)) == {c[1] for c in columns}, name
        assert conn.execute("SELECT script_name, result_json FROM job_history").fetchall() == [("a.py", None)]
        assert conn.execute("SELECT command, source FROM audit_log").fetchall() == [("run", "discord")]
        assert conn.execute("SELECT video_path, resolved_at FROM pending_approvals").fetchall() == [("clip.mp4", None)]
        db_schema.ensure(conn)
    copies = os.listdir(old_db.parent / "backups")
    assert copies == ["db_before_schema_1_from_0.db"]
    with closing(sqlite3.connect(old_db.parent / "backups" / copies[0])) as copy:
        assert "result_json" not in _columns(copy, "job_history") and copy.execute("SELECT COUNT(*) FROM job_history").fetchone()[0] == 1


def test_a_new_database_has_every_table_and_no_copy(tmp_path):
    with closing(db.connect(str(tmp_path / "new.db"))) as conn:
        db_schema.ensure(conn)
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert set(db_schema.TABLES) <= tables and not (tmp_path / "backups").exists()


def test_a_database_from_a_newer_version_is_left_alone(old_db):
    with closing(db.connect(str(old_db))) as conn:
        conn.execute("PRAGMA user_version = 99")
        db_schema.ensure(conn)
        assert "result_json" not in _columns(conn, "job_history") and conn.execute("PRAGMA user_version").fetchone()[0] == 99


def test_a_failure_in_the_middle_changes_nothing(old_db, monkeypatch):
    real = db_schema._changes
    monkeypatch.setattr(db_schema, "_changes", lambda found: real(found) + ["ALTER TABLE nope ADD COLUMN x TEXT"])
    with closing(db.connect(str(old_db))) as conn:
        with pytest.raises(sqlite3.OperationalError):
            db_schema.ensure(conn)
        assert "result_json" not in _columns(conn, "job_history") and conn.execute("PRAGMA user_version").fetchone()[0] == 0


def test_the_bot_connection_upgrades_the_same_way(old_db):
    async def run():
        async with aiosqlite.connect(old_db) as conn:
            await db_schema.ensure_async(conn)
            await db_schema.ensure_async(conn)
    asyncio.run(run())
    with closing(sqlite3.connect(old_db)) as conn:
        assert "resolved_at" in _columns(conn, "pending_approvals") and "next_try_at" in _columns(conn, "discord_outbox")


def test_processes_that_start_together_upgrade_once(old_db):
    code = f"from contextlib import closing\nfrom utils.shared import db, db_schema\nwith closing(db.connect({str(old_db)!r})) as c: db_schema.ensure(c)"
    env = {**os.environ, "PYTHONPATH": os.path.join(PROJECT_ROOT, "src")}
    started = [subprocess.Popen([sys.executable, "-c", code], env=env, stderr=subprocess.PIPE) for _ in range(4)]
    assert [(p.communicate()[1], p.returncode) for p in started] == [(b"", 0)] * 4


def test_requests_that_arrive_together_upgrade_once(old_db, capsys):
    """30.12.2026: הדף הראשון אחרי עדכון שולח כמה בקשות יחד. הן כתבו לאותו קובץ זמני, ובקשה אחת נפלה ב-WinError 32."""
    def upgrade(_):
        with closing(db.connect(str(old_db))) as conn:
            barrier.wait()
            db_schema.ensure(conn)
    barrier = threading.Barrier(8)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(upgrade, range(8)))
    assert capsys.readouterr().out == ""
    assert os.listdir(old_db.parent / "backups") == ["db_before_schema_1_from_0.db"]


def test_the_copy_of_the_first_process_is_kept(old_db, monkeypatch, capsys):
    """29.12.2026: two processes copy at the same moment. The first copy is from before the upgrade; the second may already
    be from after it, and replacing a file that is open fails with "access denied" (seen on GitHub)."""
    real = os.makedirs

    def the_other_process_was_faster(folder, **kwargs):
        real(folder, **kwargs)
        with open(os.path.join(folder, f"db_before_schema_{db_schema.VERSION}_from_0.db"), "wb") as f:
            f.write(b"first")
    monkeypatch.setattr(db_schema.os, "makedirs", the_other_process_was_faster)
    with closing(db.connect(str(old_db))) as conn:
        db_schema.ensure(conn)
    backups = old_db.parent / "backups"
    assert [(p.name, p.read_bytes()) for p in backups.iterdir()] == [(f"db_before_schema_{db_schema.VERSION}_from_0.db", b"first")]
    assert capsys.readouterr().out == ""


def test_tables_are_defined_only_here():
    found = []
    for root, _dirs, files in os.walk(os.path.join(PROJECT_ROOT, "src")):
        for name in files:
            if name.endswith((".py", ".pyw")) and name != "db_schema.py":
                with open(os.path.join(root, name), encoding="utf-8") as f:
                    found += [f"{name}: {m}" for m in re.findall(r"(?:CREATE TABLE IF NOT EXISTS|ALTER TABLE) ([a-z_]+)", f.read())]
    assert found == ["diagnostics.py: _diagnostics_check"]
