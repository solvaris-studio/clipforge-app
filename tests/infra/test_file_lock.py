# tests/infra/test_file_lock.py
#
# בודק utils/shared/file_lock.py (item: בדיקת באגים מקיפה - מנעול קצר-טווח חוצה-
# תהליכים ל-config.json) - תופס/משחרר תקין, מונע כניסה כפולה בו-זמנית,
# TimeoutError כשהמנעול תפוס ולא משתחרר, ומדלג על מנעול תקוע (PID מת/ישן מדי).
import os
import time


import pytest

import utils.shared.file_lock as file_lock_module
from utils.shared.file_lock import file_lock


def test_acquires_and_releases_lock(tmp_path):
    lock_path = str(tmp_path / "test.lock")

    with file_lock(lock_path):
        assert os.path.exists(lock_path)

    assert not os.path.exists(lock_path)  # שוחרר (נמחק) אחרי היציאה מה-with


def test_releases_lock_even_on_exception(tmp_path):
    lock_path = str(tmp_path / "test.lock")

    with pytest.raises(RuntimeError):
        with file_lock(lock_path):
            raise RuntimeError("boom")

    assert not os.path.exists(lock_path)


def test_second_caller_waits_for_first_to_release(tmp_path):
    lock_path = str(tmp_path / "test.lock")

    with file_lock(lock_path):
        # מנעול כבר תפוס - ניסיון שני עם timeout קצר אמור להיכשל
        with pytest.raises(TimeoutError):
            with file_lock(lock_path, timeout=0.2, poll_interval=0.05):
                pass


def test_raises_timeout_error_with_descriptive_message(tmp_path):
    lock_path = str(tmp_path / "test.lock")
    os.makedirs(tmp_path, exist_ok=True)
    with open(lock_path, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))  # מנעול "תפוס" ע"י תהליך חי (עצמנו)

    with pytest.raises(TimeoutError, match="לא הצלחתי לתפוס מנעול"):
        with file_lock(lock_path, timeout=0.15, poll_interval=0.05):
            pass


def test_skips_stale_lock_from_a_dead_pid(tmp_path, monkeypatch):
    lock_path = str(tmp_path / "test.lock")
    with open(lock_path, "w", encoding="utf-8") as f:
        f.write("999999999")  # PID שכמעט בוודאות לא רץ

    monkeypatch.setattr(file_lock_module, "_is_pid_alive", lambda pid: False)

    with file_lock(lock_path, timeout=1.0):
        assert os.path.exists(lock_path)


def test_skips_stale_lock_older_than_threshold(tmp_path, monkeypatch):
    lock_path = str(tmp_path / "test.lock")
    with open(lock_path, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))  # PID חי, אבל המנעול "ישן" בכל זאת

    monkeypatch.setattr(file_lock_module, "_STALE_SECONDS", 0.0)
    old_time = time.time() - 100
    os.utime(lock_path, (old_time, old_time))

    with file_lock(lock_path, timeout=1.0):
        assert os.path.exists(lock_path)


def test_creates_parent_directory_if_missing(tmp_path):
    lock_path = str(tmp_path / "nested" / "dir" / "test.lock")

    with file_lock(lock_path):
        assert os.path.exists(lock_path)


def test_sequential_acquisitions_both_succeed(tmp_path):
    lock_path = str(tmp_path / "test.lock")

    with file_lock(lock_path):
        pass
    with file_lock(lock_path):
        pass  # השני לא אמור להיתקע - הראשון שוחרר כראוי


def test_release_retries_while_a_waiter_has_the_file_open(tmp_path, monkeypatch):
    """16.11.2026: ב-Windows os.remove נכשל כל עוד ממתין קורא את ה-PID - קודם המנעול נשאר תפוס (עם PID חי) ~10 שניות."""
    lock_path = str(tmp_path / "x.lock")
    real_remove = os.remove
    failures = {"left": 3}

    def flaky_remove(path):
        if path == lock_path and failures["left"]:
            failures["left"] -= 1
            raise PermissionError(13, "in use")
        real_remove(path)

    monkeypatch.setattr(file_lock_module.os, "remove", flaky_remove)
    with file_lock(lock_path):
        pass
    assert not os.path.exists(lock_path)
    with file_lock(lock_path, timeout=0.2):   # הבא נכנס מיד, בלי לחכות שהמנעול "יתיישן"
        pass


def test_a_lock_that_is_being_written_is_not_taken(tmp_path):
    lock_path = str(tmp_path / "test.lock")
    open(lock_path, "w").close()                       # נוצר, וה-PID עוד לא נכתב
    with pytest.raises(TimeoutError):
        with file_lock(lock_path, timeout=0.2, poll_interval=0.02):
            pass
    old = time.time() - 5
    os.utime(lock_path, (old, old))                    # ריק כבר חמש שניות: מי שיצר אותו מת
    with file_lock(lock_path, timeout=1.0):
        assert os.path.exists(lock_path)


@pytest.mark.parametrize("times", [3, None])
def test_a_lock_mid_deletion_is_waited_for_and_a_folder_without_permission_is_an_error(tmp_path, monkeypatch, times):
    lock_path = str(tmp_path / "test.lock")
    real_open, denied = os.open, []

    def _open(path, flags, *args, **kwargs):
        if path == lock_path and flags & os.O_EXCL and (times is None or len(denied) < times):
            denied.append(1)
            raise PermissionError(13, "Access is denied", path)
        return real_open(path, flags, *args, **kwargs)

    monkeypatch.setattr(file_lock_module.os, "open", _open)
    if times is None:
        with pytest.raises(PermissionError):
            with file_lock(lock_path, timeout=0.2, poll_interval=0.02):
                pass
    else:
        with file_lock(lock_path, timeout=5, poll_interval=0.01):
            assert os.path.exists(lock_path)


def test_leaving_does_not_remove_a_lock_someone_else_took(tmp_path):
    lock_path = str(tmp_path / "test.lock")
    with file_lock(lock_path):
        with open(lock_path, "w", encoding="utf-8") as f:
            f.write("4242")                            # התיישן, ותהליך אחר תפס אותו בינתיים
    assert os.path.exists(lock_path)
