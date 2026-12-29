# tests/web/test_web_app_starts.py
#
# 29.12.2026: מפעיל את web_app.py כתהליך אמיתי ומחכה שיענה. שאר הבדיקות מייבאות את המודול, ולכן שגיאה בקוד ההפעלה
# (__main__) לא נתפסה: שורה שזזה ל-else הפילה את השרת בכל מחשב בלי Tailscale.
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from urllib.parse import urlsplit

import pytest

from tests import PROJECT_ROOT

WEB_APP = os.path.join(PROJECT_ROOT, "src", "entrypoints", "web_app.py")
# כתובת Tailscale מדומה: רק מה שהקוד מדפיס וסומך עליו. ההאזנה נשארת על המחשב עצמו
FAKE_TAILSCALE = """
import runpy, sys
sys.path.insert(0, {src!r})
from utils.shared import tailscale
tailscale.bind_hosts = lambda *a, **k: (["127.0.0.1"], "100.64.0.9", "")
tailscale.magicdns_name = lambda ip: "pc.example.ts.net"
sys.argv = [{path!r}, "--port", {port!r}]
runpy.run_path({path!r}, run_name="__main__")
"""


def _free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return str(sock.getsockname()[1])


@pytest.mark.parametrize("tailscale", [False, True])
def test_the_real_server_starts_and_answers(tmp_path, tailscale):
    port, log = _free_port(), tmp_path / "server.log"
    env = {**os.environ, "CLIPFORGE_DATA_DIR": str(tmp_path / "data"), "CLIPFORGE_WORKSPACE_DIR": str(tmp_path / "workspace"),
           "PYTHONIOENCODING": "utf-8"}
    code = FAKE_TAILSCALE.format(src=os.path.join(PROJECT_ROOT, "src"), path=WEB_APP, port=port)
    command = [sys.executable, "-c", code] if tailscale else [sys.executable, WEB_APP, "--port", port]
    with open(log, "wb") as out:
        server = subprocess.Popen(command, cwd=PROJECT_ROOT, env=env, stdout=out, stderr=subprocess.STDOUT)
    try:
        deadline = time.monotonic() + 90
        while True:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as response:
                    assert response.status == 200
                break
            except OSError:
                assert server.poll() is None and time.monotonic() < deadline, log.read_text(encoding="utf-8", errors="replace")[-3000:]
                time.sleep(0.2)
    finally:
        server.kill()
        server.wait(30)
    hosts = {urlsplit(url).hostname for url in re.findall(r"https?://\S+", log.read_text(encoding="utf-8", errors="replace"))}
    assert any(host == "pc.example.ts.net" for host in hosts) is tailscale, hosts
