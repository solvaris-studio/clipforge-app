# dev/check_package.py
#
# 28.12.2026 (2.5): פותח את ה-zip לתיקייה נקייה, מפעיל אותו כמו משתמש (ClipForge.exe, או launcher.pyw כשאין exe), מחכה
# שהאפליקציה תענה עם הגרסה הנכונה, וסוגר אותה. בדיקת הייבוא של build_portable לא מריצה את ה-launcher ואת ה-exe - חבילה
# שלא נפתחת הייתה יוצאת. הנתונים בתוך התיקייה הזמנית, והדפדפן לא נפתח. ספרייה סטנדרטית בלבד (רץ גם ב-release.yml).
#
#   python dev/check_package.py dist/ClipForge-2.5.0-win64.zip
import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

PORT = 8878   # dev/portable/launcher.pyw
WAIT_SECONDS = 180
NAME = re.compile(r"ClipForge-(\d+\.\d+\.\d+)-win64\.zip$")


def clean_env(root):
    """סביבה של מחשב נקי: הנתונים ליד האפליקציה, ו-"הדפדפן" הוא פייתון של החבילה שלא עושה כלום."""
    drop = ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "CLIPFORGE_DATA_DIR", "CLIPFORGE_WORKSPACE_DIR")
    env = {k: v for k, v in os.environ.items() if k.upper() not in drop}
    python = os.path.join(root, "python", "python.exe").replace("\\", "/")
    return {**env, "CLIPFORGE_NO_SCHTASKS": "1", "BROWSER": f"{python} -c pass %s"}


def start_command(root, need_exe=False):
    exe = os.path.join(root, "ClipForge.exe")
    if os.path.isfile(exe):
        return [exe]
    if need_exe:
        raise SystemExit("אין ClipForge.exe בחבילה - winget לא יכול להתקין אותה")
    return [os.path.join(root, "python", "pythonw.exe"), os.path.join(root, "launcher.pyw")]


def port_open():
    with socket.socket() as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", PORT)) == 0


def running_version():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/manifest.json", timeout=5) as response:
            return str(json.loads(response.read().decode("utf-8")).get("version") or "")
    except Exception:
        return None


def page_status(root):
    """הדף עצמו, עם הטוקן שהחבילה כתבה."""
    for current, _dirs, files in os.walk(os.path.join(root, "data")):
        for name in files:
            if "token" in name and name.endswith(".txt"):
                with open(os.path.join(current, name), encoding="utf-8") as f:
                    request = urllib.request.Request(f"http://127.0.0.1:{PORT}/", headers={"Cookie": "web_app_token=" + f.read().strip()})
                with urllib.request.urlopen(request, timeout=30) as response:
                    return response.status if b"ClipForge" in response.read() else 0
    return 0


def launcher_log(root):
    """סוף הלוג של ההפעלה - שם הסיבה כשהשרת קרס."""
    path = os.path.join(root, "data", "logs", "portable_launcher.log")
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()[-3000:]
    except OSError:
        return "אין לוג - ה-launcher לא הגיע להפעלת השרת."


def stop(root):
    """עוצר רק תהליכים שרצים מתוך התיקייה הזמנית הזו."""
    script = ("$root = $env:CLIPFORGE_CHECK_ROOT; Get-Process | Where-Object { $_.Path -and "
              "$_.Path.StartsWith($root, [StringComparison]::OrdinalIgnoreCase) } | Stop-Process -Force")
    subprocess.run(["powershell", "-NoProfile", "-Command", script], env={**os.environ, "CLIPFORGE_CHECK_ROOT": root + os.sep}, check=False)


def check(zip_path, need_exe=False, wait=WAIT_SECONDS):
    match = NAME.search(os.path.basename(zip_path))
    if not match:
        raise SystemExit(f"שם קובץ לא צפוי: {zip_path}")
    if port_open():
        raise SystemExit(f"הפורט {PORT} תפוס - ClipForge כבר רץ במחשב הזה. לסגור אותו ולנסות שוב.")
    version = match.group(1)
    folder = tempfile.mkdtemp(prefix="cf_check_")
    root = os.path.realpath(os.path.join(folder, f"ClipForge-{version}-win64"))
    try:
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(folder)
        started = time.time()
        subprocess.Popen(start_command(root, need_exe), cwd=root, env=clean_env(root))
        while (found := running_version()) is None:
            if time.time() - started > wait:
                raise SystemExit(f"האפליקציה לא עלתה תוך {wait} שניות.\n{launcher_log(root)}")
            time.sleep(1)
        seconds = time.time() - started
        if found != version:
            raise SystemExit(f"עלתה גרסה {found!r} במקום {version}")
        if (status := page_status(root)) != 200:
            raise SystemExit(f"הדף הראשי לא נטען ({status})")
        return seconds
    finally:
        stop(root)
        for _ in range(10):   # Windows משחרר את הקבצים רגע אחרי שהתהליך נעצר
            shutil.rmtree(folder, ignore_errors=True)  # safe: the temp folder this check created
            if not os.path.exists(folder):
                break
            time.sleep(1)


def main(argv=None):
    parser = argparse.ArgumentParser(description="מפעיל את החבילה מתיקייה נקייה ובודק שהיא עולה")
    parser.add_argument("zip")
    parser.add_argument("--need-exe", action="store_true", help="נכשל כשאין ClipForge.exe בחבילה")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(f"החבילה עלתה תוך {check(args.zip, args.need_exe):.0f} שניות, והדף הראשי נטען")
    return 0


if __name__ == "__main__":
    sys.exit(main())
