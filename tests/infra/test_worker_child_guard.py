# סקריפט שרץ, וגם מה שהוא מפעיל, נסגרים כשהאפליקציה נהרגת באמצע (utils/shared/worker.py + child_guard)
import os
import subprocess
import sys
import time

import psutil
import pytest

from tests import PROJECT_ROOT

APP = """
import sys, time
sys.path.insert(0, {src!r})
from utils.shared.worker import worker
worker.{call}
time.sleep(60)
"""
SCRIPT = """
import os, subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
with open({out!r} + ".tmp", "w") as f:
    f.write(f"{{os.getpid()}} {{child.pid}}")
os.replace({out!r} + ".tmp", {out!r})
time.sleep(60)
"""


@pytest.mark.skipif(sys.platform != "win32", reason="Windows job objects")
def test_a_script_does_not_start_before_it_is_tied(monkeypatch):
    """בעומס עובר זמן בין ההפעלה לשיוך - תהליך שהסקריפט הפעיל בינתיים היה נשאר לרוץ אחרי שהאפליקציה נסגרה."""
    from utils.shared import child_guard
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], creationflags=child_guard.SUSPENDED)
    try:
        time.sleep(0.5)
        assert psutil.Process(process.pid).children() == [] and psutil.Process(process.pid).cpu_times().user == 0
        assert child_guard.tie_and_resume(process)
        assert _until(lambda: psutil.Process(process.pid).num_threads() > 1 or psutil.Process(process.pid).children(), 20)
    finally:
        for child in psutil.Process(process.pid).children(recursive=True):
            child.kill()
        process.kill()


def _until(condition, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.05)
    return False


@pytest.mark.skipif(sys.platform != "win32", reason="Windows job objects")
def test_a_running_script_and_its_children_die_with_the_app(tmp_path):
    out, script = str(tmp_path / "pids"), tmp_path / "script.py"
    script.write_text(SCRIPT.format(out=out), encoding="utf-8")
    call = f"add_script_task({str(script)!r}, {str(tmp_path)!r}, lambda *a: None, concurrency='light')"
    app = subprocess.Popen([sys.executable, "-c", APP.format(src=os.path.join(PROJECT_ROOT, "src"), call=call)])
    pids = []
    try:
        assert _until(lambda: os.path.exists(out), 40)
        with open(out) as f:
            pids = [int(pid) for pid in f.read().split()]
        assert all(psutil.pid_exists(pid) for pid in pids)
        app.kill()
        app.wait()
        assert _until(lambda: not any(psutil.pid_exists(pid) for pid in pids), 10)
    finally:
        for pid in [app.pid, *pids]:
            if psutil.pid_exists(pid):
                psutil.Process(pid).kill()
