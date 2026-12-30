# dev/make_screenshots.py
#
# 30.10.2026 (הכנה להפצה ציבורית): מייצר מחדש את צילומי המסך של ה-README - docs/images/<מסך>.png באנגלית ו-docs/images/he/
# בעברית - מנתוני דמה בלבד. data/, ‏workspace/ ותיקיית הייצוא מופנים לתיקייה זמנית ב-%TEMP% (CLIPFORGE_DATA_DIR,
# CLIPFORGE_WORKSPACE_DIR, CLIPFORGE_EXPORT_DIR) לפני שמשהו מ-src/ מיובא, כך שאף קובץ של המשתמש לא נקרא ולא נכתב, ואין
# בתמונות שום שם אישי. השרת רץ בתוך התהליך על פורט פנוי (לא 8878) בלי בדיקת עדכונים ברשת, והדפדפן הוא Edge דרך Playwright,
# כמו בטסטי הדפדפן (tests/conftest.py). צריך ffmpeg (ffmpeg/bin או PATH) לקליפים ולתמונות הממוזערות.
#
#   uv run python dev/make_screenshots.py            # שתי השפות
#   uv run python dev/make_screenshots.py --lang en  # רק אנגלית
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCREENS = ("home", "studio", "simple", "branding", "dataviz", "outputs", "notifications", "phone",
           "recording", "recording_console", "encoders", "packages", "shorts")   # 17.11.2026: המסכים של 2.0
DESKTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}

# נתוני הטלפון מזויפים בדף (כמו tests/web/test_web_app_phone_browser.py) - service worker מטפל ב-fetch, אז page.route לא
# תופס אותם. שום POST לא יוצא לשרת.
PHONE_FAKE = """([he, clip]) => {
  const now = Date.now() / 1000;
  const queue = {paused: false, resume_at: null,
                 pending: [{id: 2, label: he ? 'קליפים מהשבוע' : 'This week\\'s clips', folder: 'D:/Videos/Week 44'}],
                 running: {script: 'video_editor.py', run_id: 'r3', started_at: now - 95}};
  const approvals = [{id: 1, path: clip, name: 'match_03.mp4', game: 'Gameplay', created_at: '2026-10-30'}];
  const runs = {runs: [
    {id: 'r2', folder: 'D:/Videos/Week 43', status: 'success', started_at: '2026-10-29T18:20:00', profile_name: 'Shorts'},
    {id: 'r1', folder: 'D:/Videos/Trip', status: 'success', started_at: '2026-10-28T11:05:00', profile_name: 'TikTok'}]};
  const realFetch = window.fetch;
  const json = (body) => Promise.resolve(new Response(JSON.stringify(body), {status: 200, headers: {'Content-Type': 'application/json'}}));
  window.fetch = (url, options = {}) => {
    const u = String(url);
    if ((options.method || 'GET') !== 'GET') return json({ok: true});
    if (u === '/api/render_queue') return json(queue);
    if (u === '/api/approvals') return json(approvals);
    if (u === '/api/video_editor/runs') return json(runs);
    return realFetch(url, options);
  };
}"""

# 17.11.2026 (2.0): מסך ההקלטה, הייבוא והמקודדים מציגים את החומרה והתיקיות של המחשב שמצלם (שמות התקנים, נתיבים עם שם
# המשתמש). בצילומים הם מוחלפים בנתוני דוגמה, באותה שיטה כמו נתוני הטלפון. שום POST לא יוצא לשרת, ושום הקלטה לא מתחילה.
RECORDING_FAKE = """([he, console]) => {
  const realFetch = window.fetch;
  const json = (body) => Promise.resolve(new Response(JSON.stringify(body), {status: 200, headers: {'Content-Type': 'application/json'}}));
  const devices = {video: [{name: 'Game Capture HD60 X', alternative: ''}, {name: 'Facecam Pro', alternative: ''}],
                   audio: [{name: 'Game Capture HD60 X Audio', alternative: ''}, {name: 'Microphone (USB)', alternative: ''}]};
  const status = {engine: 'ffmpeg', recording_path: '', replay: !console, replay_buffered_seconds: 58, error: null,
                  notice: console ? (he ? 'הכרטיס מכריז על 60 פריימים ב-1920x1080 אבל נותן 30. מקליט ב-1920x1080 ב-30 פריימים'
                                           : 'הכרטיס מכריז על 60 פריימים ב-1920x1080 אבל נותן 30. מקליט ב-1920x1080 ב-30 פריימים') : null,
                  recording: false, last_saved: console ? null : 'D:/ClipForge/imports/replay_20261117_203114.mp4'.replaceAll('/', String.fromCharCode(92)), hotkeys: !console, import: {}};
  const sources = [{id: 'nvidia', label: 'NVIDIA App / ShadowPlay', new: 3}, {id: 'ps5:F:', label: 'PlayStation 5 (F:)', new: 5},
                   {id: 'switch:G:', label: 'Nintendo Switch (G:)', new: 2}, {id: 'steam', label: 'Steam', new: 1},
                   {id: 'obs', label: 'OBS', new: 0}];
  const encoders = {setting: 'auto', env_override: false,
                    choices: [{id: 'auto', label: he ? 'אוטומטי' : 'Automatic'}, {id: 'nvenc', label: 'NVIDIA (NVENC)'}, {id: 'amf', label: 'AMD (AMF)'},
                              {id: 'qsv', label: 'Intel (Quick Sync)'}, {id: 'cpu', label: 'CPU'}],
                    available: {nvenc: ['hevc', 'av1'], amf: [], qsv: ['hevc'], cpu: ['hevc', 'av1']}, effective: {hevc: 'nvenc', av1: 'nvenc'}};
  window.fetch = async (url, options = {}) => {
    const u = String(url).split('?')[0];
    if (u === '/api/video_editor/probe_batch') return realFetch(url, options);   // the Shorts screen asks about its files
    if ((options.method || 'GET') !== 'GET') return json({ok: true});
    if (u === '/api/recording/devices') return json(devices);
    if (u === '/api/recording/status') return json(status);
    if (u === '/api/recording/screens') return json({screens: [{index: 0, primary: true, width: 3840, height: 2160, hz: 144}, {index: 1, primary: false, width: 1920, height: 1080, hz: 60}]});
    if (u === '/api/recording/import/sources') return json({sources});
    if (u === '/api/encoders') return json(encoders);
    if (u === '/api/recording/settings') {
      const data = await (await realFetch(url, options)).json();
      Object.assign(data.settings, {mic: 'Microphone (USB)', facecam: 'Facecam Pro', replay_seconds: 60, fps: 60, codec: 'hevc'},
                    console ? {source: 'device', console: 'ps5', device_video: 'Game Capture HD60 X', device_audio: 'Game Capture HD60 X Audio'} : {});
      data.loopback = true;
      return json(data);
    }
    return realFetch(url, options);
  };
}"""

# 29.12.2026 (2.5): מסך הבית - שני פרויקטים, שלוש ריצות וקליפ שמחכה לאישור
HOME_FAKE = """([clip, approval]) => {
  const realFetch = window.fetch;
  const ago = (hours) => new Date(Date.now() - hours * 3600e3).toISOString();
  const answers = {
    '/api/editor_projects': {projects: [
      {folder: 'D:/Clips/Neon Drive', name: 'Neon Drive', folder_exists: true, targets: ['shorts', 'tiktok'], updated_at: ago(1), first_file: clip},
      {folder: 'D:/Clips/Star Patrol', name: 'Star Patrol', folder_exists: true, targets: ['shorts'], updated_at: ago(26), first_file: clip.replace('match_01', 'match_03')},
      {folder: 'D:/Clips/Forest Run', name: 'Forest Run', folder_exists: true, targets: [], updated_at: ago(80), first_file: clip.replace('match_01', 'match_02')}]},
    '/api/history': [
      {script: 'video_editor.py', status: 'success', duration: 754, started_at: ago(1), result: {files_created: 12, errors: 0}, summary: ''},
      {script: 'long_to_shorts.py', status: 'success', duration: 212, started_at: ago(5), result: {files_created: 5, errors: 0}, summary: ''},
      {script: 'dataviz_maker.py', status: 'success', duration: 95, started_at: ago(26), result: {files_created: 1, errors: 0}, summary: ''}],
    '/api/approvals': [{path: approval, filename: 'match_01.mp4'}],
    '/api/dataviz/packages': [],
    '/api/backup/daily': {enabled: true, last_ok: ago(9), last_error: null, same_drive: false}};
  window.fetch = async (url, options = {}) => {
    const u = String(url).split('?')[0];
    if ((options.method || 'GET') === 'GET' && u in answers) return new Response(JSON.stringify(answers[u]), {status: 200, headers: {'Content-Type': 'application/json'}});
    return realFetch(url, options);
  };
}"""

CSV_HEAD = "date,fruit,tons\n"
FRUITS = {"Apples": 40, "Bananas": 25, "Cherries": 12, "Dates": 8, "Grapes": 30, "Mangoes": 6, "Oranges": 35, "Pears": 15}


def _ffmpeg():
    sys.path.insert(0, os.path.join(ROOT, "src"))
    from utils.shared.ffmpeg_locator import get_ffmpeg_exe
    return get_ffmpeg_exe()


RECORDING = "stream_2026-12-20.mp4"
RECORDING_PEAKS = ((21, 1.0), (63, 0.82), (98, 0.5), (131, 0.66), (166, 0.42), (203, 0.74), (228, 0.35))   # second, loudness


def _make_recording(painter, ffmpeg, folder):
    """A four-minute "stream" for the Shorts screen: six scenes, quiet noise, and seven loud moments."""
    os.makedirs(folder)
    parts = []
    for i in range(6):
        parts.append(os.path.join(folder, f"part{i}.mp4"))
        painter.clip(parts[-1], seconds=40, seed=i)
    loud = "+".join(f"{level}*exp(-abs(t-{at})*1.6)" for at, level in RECORDING_PEAKS)
    inputs = [arg for part in parts for arg in ("-i", part)]
    subprocess.run([ffmpeg, "-v", "error", "-y", *inputs, "-f", "lavfi", "-i", "anoisesrc=r=44100:c=pink:a=0.9:d=240:seed=7", "-filter_complex",
                    "".join(f"[{i}:v]" for i in range(6)) + f"concat=n=6:v=1[v];[6:a]volume='0.03+0.02*sin(t*0.9)*sin(t*0.37)+{loud}':eval=frame[a]",
                    "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                    os.path.join(folder, RECORDING)], check=True, timeout=180)
    for part in parts:
        os.remove(part)


def _fruit_csv():
    rows = []
    for year in range(2018, 2026):
        for month in (1, 4, 7, 10):
            step = (year - 2018) * 4 + month // 3
            for i, (fruit, base) in enumerate(FRUITS.items()):
                growth = 1 + step * (0.02 + 0.012 * ((i * 3) % 7))
                rows.append(f"{year}-{month:02d}-01,{fruit},{round(base * growth, 1)}")
    return CSV_HEAD + "\n".join(rows) + "\n"


# 30.10.2026: ההתראות לדוגמה בשפת הצילום - בצילום העברי הן היו נשארות באנגלית
NOTIFICATIONS = {
    "en": (("run", "3 videos are ready", "Gameplay - Shorts and YouTube", "ok", "outputs"),
           ("dataviz", "Fruit harvest exported", "1080p, 45 seconds", "ok", "outputs"),
           ("approval", "A new clip is waiting for approval", "match_03.mp4", "info", "bot"),
           ("disk", "The export drive is 85% full", "D:\\ - 120 GB free", "warn", ""),
           ("run", "A run stopped", "Week 43 - the source file is missing", "bad", "scripts")),
    "he": (("run", "3 סרטונים מוכנים", "Gameplay - Shorts ו-YouTube", "ok", "outputs"),
           ("dataviz", "קציר הפירות יוצא", "1080p, ‏45 שניות", "ok", "outputs"),
           ("approval", "קליפ חדש מחכה לאישור", "match_03.mp4", "info", "bot"),
           ("disk", "כונן הייצוא מלא ב-85%", "נשארו 120GB פנויים", "warn", ""),
           ("run", "ריצה נעצרה", "שבוע 43 - קובץ המקור חסר", "bad", "scripts")),
}


def seed_notifications(lang):
    """מרוקן את ההתראות של נתוני הדמה ומוסיף את אלה של השפה (ה-DB הזמני של הצילומים, לא של המשתמש)."""
    from utils.shared import notification_log
    with notification_log._open("") as conn:   # אין API למחיקה - זה DB של תיקיית הדמה הזמנית בלבד
        conn.execute("DELETE FROM notifications")
    for kind, title, body, level, target in NOTIFICATIONS[lang]:
        notification_log.add(kind, title, body, level=level, target=target)


def seed(tmp, ffmpeg):
    """נתוני הדמה: שלושה קליפים לסטודיו, כמה תוצרים, פרק אחד בעורך הגרפים והתראות. הקליפים מצוירים ב-dev/demo_scenes.py."""
    import demo_scenes
    clips = os.path.join(tmp, "videos", "Gameplay")
    os.makedirs(clips)
    workspace = os.environ["CLIPFORGE_WORKSPACE_DIR"]
    outputs = [("studio/vertical", "match_01_shorts.mp4", "1080x1920", 0), ("studio/vertical", "match_02_shorts.mp4", "1080x1920", 1),
               ("studio/horizontal", "match_03_youtube.mp4", "1280x720", 2), ("dataviz/outputs/horizontal", "fruit_harvest.mp4", "1280x720", "race"),
               ("timelapses/horizontal", "build_timelapse.mp4", "1280x720", 4), ("highlight_reels/vertical", "best_of_october.mp4", "1080x1920", 5)]
    now = time.time()
    with demo_scenes.Painter(ffmpeg) as painter:
        for i in range(1, 4):
            painter.clip(os.path.join(clips, f"match_{i:02d}.mp4"), seed=i - 1)
        _make_recording(painter, ffmpeg, os.path.join(tmp, "videos", "Recordings"))
        for age, (folder, name, size, scene) in enumerate(outputs):
            path = os.path.join(workspace, *folder.split("/"), name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            painter.clip(path, size=size, seconds=4, seed=scene)
            os.utime(path, (now - age * 5400, now - age * 5400))

    from dataviz.web.episodes import create_episode
    from utils.shared import data_paths
    root = data_paths.dataviz_root(os.environ["CLIPFORGE_DATA_DIR"])
    create_episode(root, {
        "name": "fruit_harvest", "title": "Fruit harvest", "subtitle": "Tons per quarter (demo data)", "chart": "bar_race",
        "theme": "dark", "time_column": "date", "value_column": "tons", "group_column": "fruit", "period": "day", "csv_text": _fruit_csv()})
    # 31.10.2026: התוויות של הפרק באנגלית - ברירות המחדל של dataviz/config.py בעברית, והן מופיעות בשדות של העורך
    import yaml
    config_path = os.path.join(root, "dataviz_episodes", "fruit_harvest", "config.yaml")
    with open(config_path, encoding="utf-8") as f:
        config = yaml.safe_load(f)
    config.update({"labels": {"date_format": "%b %d, %Y", "record": "New record: {entity}", "others": "Others"},
                   "outro": {"places": ["1st place", "2nd place", "3rd place"]},
                   "scatter": {"x_label": "Total", "y_label": "In the last 30 days"}})
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(config, f, allow_unicode=True, sort_keys=False)

    approval = os.path.join(workspace, "clips", "match_03.mp4")   # תור האישור (CLIPS_DIR) - הנגן בטלפון מנגן ממנו
    os.makedirs(os.path.dirname(approval))
    shutil.copy2(os.path.join(clips, "match_03.mp4"), approval)

    return clips, approval


def start_server():
    import socket
    import uvicorn
    from entrypoints import web_app
    web_app.check_for_update = lambda *_args, **_kwargs: None   # בלי פנייה ל-GitHub בכל טעינת דף
    web_app.limiter.enabled = False
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(web_app.app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    deadline = time.time() + 30
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    if not server.started:
        raise RuntimeError("the web app didn't start")
    return server, f"http://127.0.0.1:{port}/?token={web_app.ACCESS_TOKEN}"


def _context(browser, lang, viewport, mode="regular"):
    context = browser.new_context(viewport=viewport, locale="he-IL" if lang == "he" else "en-US", service_workers="block",
                                  device_scale_factor=1)
    context.add_init_script(f"""try {{ localStorage.setItem('uiLang', '{lang}'); localStorage.setItem('veMode', JSON.stringify('{mode}'));
      localStorage.setItem('dvzMode', 'regular'); }} catch (e) {{}}""")
    return context


# כתוביות עם שבירת שורות, מסגרת מעוגלת ושכבת שם הקובץ - מדמה את מה שמשתמש היה מגדיר בסטודיו (שדות + אירועי input/change)
BRANDING = """() => {
  const set = (id, value) => {
    const el = document.getElementById(id);
    if (el.type === 'checkbox') el.checked = !!value; else el.value = value;
    el.dispatchEvent(new Event('input', {bubbles: true}));
    el.dispatchEvent(new Event('change', {bubbles: true}));
  };
  set('veKeepAudio', true); set('veCaptions', true); set('veCaptionStyle', 'box'); set('veCaptionFontSize', 28); set('veCaptionMaxChars', 8);
  addVeLayerCard('frame'); set('veFrameThickness', 14); set('veFrameColor', '#FF8A4C'); set('veFrameRadius', 46);
  addVeLayer('filename');
}"""


def open_studio(page, clips):
    """פותח את הסטודיו על תיקיית הקליפים, עם הנגן החי על פריים אחד (בשני המצבים, הפשוט והרגיל)."""
    page.evaluate("() => selectScript(state.scripts.find(s => s.id.endsWith('video_editor.py')).id)")
    page.evaluate("() => setVeFocus(true)")
    page.wait_for_function("() => document.body.classList.contains('ve-focus')")
    page.evaluate("(f) => { document.getElementById('folderInput').value = f; onFolderTyped(); }", clips)
    page.wait_for_selector("#veQueueList .ve-queue-row", state="attached", timeout=30000)   # במצב הפשוט התור מוסתר
    page.wait_for_function("() => _veInLiveMode() && document.getElementById('veLiveVideo').readyState >= 2", timeout=30000)
    page.evaluate("() => { const bar = document.getElementById('veStartFromBar'); if (bar) bar.hidden = true; }")   # שאלת "להתחיל מ:"
    page.evaluate("() => { const v = document.getElementById('veLiveVideo'); v.currentTime = 2.5; }")
    page.wait_for_function("() => !document.getElementById('veLiveVideo').seeking")
    page.wait_for_load_state("networkidle")


# נתיב התיקייה הזמנית (עם שם המשתמש ב-Windows) לא נכנס לתמונה: רגע לפני כל צילום, כל טקסט ושדה גלוי שמכילים אותו מקבלים
# נתיב דוגמה, ואז נבדק שבדף הגלוי אין לא את הנתיב ולא את שם המשתמש - אחרת הסקריפט נעצר בלי לשמור את התמונה
MASK = r"""([paths, user]) => {
  const clean = (text) => paths.reduce((out, path) => out.split(path).join('D:\\ClipForge'), text);
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (paths.some(path => node.nodeValue.includes(path))) node.nodeValue = clean(node.nodeValue);
  }
  const inputs = [...document.querySelectorAll('input, textarea')].filter(el => el.checkVisibility());
  for (const el of inputs) if (paths.some(path => el.value.includes(path))) el.value = clean(el.value);
  const shown = (document.body.innerText + ' ' + inputs.map(el => el.value).join(' ')).toLowerCase();
  return [...paths, user].filter(needle => needle && shown.includes(needle.toLowerCase()));
}"""


SHOWN = r"""([paths, user]) => {
  const inputs = [...document.querySelectorAll('input, textarea')].filter(el => el.checkVisibility());
  const shown = (document.body.innerText + ' ' + inputs.map(el => el.value).join(' ')).toLowerCase();
  return [...paths, user].filter(needle => needle && shown.includes(needle.toLowerCase()));
}"""


def _ready(page, url):
    page.goto(url)
    page.wait_for_function("() => typeof state !== 'undefined' && state.scripts && state.scripts.length > 0", timeout=30000)


def save_picture(page, path, tmp, user=None, tries=5):
    """מצלם ושומר רק תמונה נקייה. 30.12.2026: ב-2.5.0 תיקיית הייצוא נטענה בין ההסתרה לצילום, והנתיב עם שם המשתמש נכנס לתמונה.
    לכן בודקים שוב מיד אחרי הצילום: אם היה מה להסתיר, התמונה נזרקת ומצלמים שוב."""
    user = os.environ.get("USERNAME", "") if user is None else user
    needles = [[tmp, tmp.replace("\\", "/")], user if len(user) > 2 else ""]
    for _ in range(tries):
        leaks = page.evaluate(MASK, needles)
        if leaks:
            break
        picture = page.screenshot()
        leaks = page.evaluate(SHOWN, needles)
        if not leaks:
            with open(path, "wb") as f:
                f.write(picture)
            return
    raise RuntimeError(f"{os.path.basename(path)}: the page shows {leaks} - not saving this screenshot")


def phones_side_by_side(pictures, out, rtl):
    from PIL import Image, ImageDraw
    canvas = Image.new("RGB", (DESKTOP["width"], DESKTOP["height"]), "#12161d")
    for n, path in enumerate(reversed(pictures) if rtl else pictures):
        phone = Image.open(path).convert("RGB")
        mask = Image.new("L", (phone.width * 4, phone.height * 4), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), radius=128, fill=255)
        x = (DESKTOP["width"] - len(pictures) * phone.width) // (len(pictures) + 1) * (n + 1) + phone.width * n
        y = (DESKTOP["height"] - phone.height) // 2
        ImageDraw.Draw(canvas).rounded_rectangle((x - 6, y - 6, x + phone.width + 5, y + phone.height + 5), radius=38, fill="#05070c", outline="#4a5364", width=1)
        canvas.paste(phone, (x, y), mask.resize(phone.size, Image.LANCZOS))
    canvas.save(out)


def shoot(browser, url, lang, demo, out_dir):
    clips, approval, tmp, pictures = demo
    os.makedirs(out_dir, exist_ok=True)
    seed_notifications(lang)

    def shot(page, name):
        page.evaluate("() => document.getElementById('toastHost')?.replaceChildren()")   # הודעות קופצות מהשלבים הקודמים
        save_picture(page, os.path.join(out_dir, f"{name}.png"), tmp)

    context = _context(browser, lang, DESKTOP, mode="simple")   # המצב הפשוט של הסטודיו - הממשק למי שרק רוצה סרטון
    page = context.new_page()
    _ready(page, url)
    if lang == "en":   # מסך הפתיחה של הסטודיו לפני שבוחרים תיקייה - למדריך docs/getting_started.md (באנגלית בלבד)
        page.evaluate("() => selectScript(state.scripts.find(s => s.id.endsWith('video_editor.py')).id)")
        page.wait_for_selector("text=Choose a folder with videos", timeout=30000)
        page.wait_for_load_state("networkidle")
        shot(page, "start")
    open_studio(page, clips)
    page.wait_for_function("() => { const looks = [...document.querySelectorAll('.ve-look-thumb img')]; return looks.length > 4 && looks.every(i => i.src.startsWith('data:') || i.src.startsWith('blob:')); }", timeout=30000)
    shot(page, "simple")
    context.close()

    context = _context(browser, lang, DESKTOP)
    page = context.new_page()
    _ready(page, url)
    open_studio(page, clips)
    shot(page, "studio")

    # מראה המותג של 1.2: מסגרת עם פינות מעוגלות, שם הקובץ על הפלט וכתובית שנשברת בשורות - הכול בנגן החי
    page.set_viewport_size({"width": 1440, "height": 1060})   # גבוה יותר: שדה עיגול הפינות והסרגל התחתון נכנסים בלי להיחתך
    page.evaluate(BRANDING)
    page.wait_for_function("() => !!document.querySelector('#veLiveOverlays .ve-live-caption') && !!document.querySelector('#veLiveOverlays .ve-live-item')", timeout=30000)
    # גוללים את אזור ההגדרות עד סופו, ומחכים ששדה עיגול הפינות של המסגרת באמת בתוך החלון - אחרת נעצרים ולא שומרים תמונה גרועה
    page.evaluate("""() => { for (let el = document.getElementById('veFrameRadius').parentElement; el; el = el.parentElement) {
      if (el.scrollHeight > el.clientHeight + 4 && getComputedStyle(el).overflowY !== 'visible') { el.scrollTop = el.scrollHeight; break; } } }""")
    page.wait_for_function("() => { const r = document.getElementById('veFrameRadius').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight; }", timeout=10000)
    page.wait_for_load_state("networkidle")
    shot(page, "branding")
    page.set_viewport_size(DESKTOP)

    page.evaluate("() => { closeVeEditor(); switchTab('dataviz'); }")
    page.wait_for_function("() => typeof dvzState !== 'undefined' && dvzState.selected === 'fruit_harvest'", timeout=30000)
    page.wait_for_function("() => (document.getElementById('dvzPreviewImg') || {}).src?.startsWith('blob:')", timeout=60000)
    page.wait_for_function("() => (document.getElementById('dvzSavedTo') || {}).textContent?.includes(':')", timeout=30000)   # נטען אחרי התצוגה
    page.wait_for_function("() => [...document.querySelectorAll('#dvzStrip img')].length === 10 && [...document.querySelectorAll('#dvzStrip img')].every(i => i.src && i.complete && i.naturalWidth)", timeout=90000)
    page.wait_for_load_state("networkidle")
    shot(page, "dataviz")

    page.evaluate("() => switchTab('outputs')")
    page.wait_for_function("() => document.querySelectorAll('#outputsList .output-card').length === 6", timeout=30000)
    page.wait_for_function("() => [...document.querySelectorAll('#outputsList .output-card img')].every(i => i.complete)", timeout=60000)
    page.wait_for_load_state("networkidle")
    shot(page, "outputs")

    # 17.11.2026 (2.0): חבילת העלאה ושליחה לדיסקורד - תוצר נבחר, עם הפלטפורמות והכפתורים
    page.evaluate("() => document.querySelector('#outputsList .output-card').click()")
    page.wait_for_function("() => !!document.querySelector('#publishPlatforms .publish-row')", timeout=30000)
    page.set_viewport_size({"width": 1440, "height": 1320})   # גבוה יותר: הנגן וכפתורי הפרסום שמתחתיו נכנסים יחד
    # פריים מהסרטון בלי פקדי הנגן - בדפדפן headless הם נשארים עם סמל טעינה
    page.evaluate("() => document.querySelectorAll('video').forEach(v => { v.muted = true; v.controls = false; v.preload = 'auto'; v.currentTime = 1; })")
    page.wait_for_function("() => [...document.querySelectorAll('video')].some(v => v.readyState >= 2 && !v.seeking)", timeout=30000)
    title, about = {"en": ("Photo finish", "The last ten seconds of the race"), "he": ("ניצחון על הקו", "עשר השניות האחרונות של המרוץ")}[lang]
    page.fill("#publishTitle", title)
    page.fill("#publishDescription", about)
    page.fill("#publishTags", "NeonDrive, racing")
    page.evaluate("() => pickPublishThumbnail()")
    page.wait_for_function("() => document.querySelector('#publishPlatforms [data-platform=tiktok]').textContent.match(/[1-9][0-9]*[/]4,000/)", timeout=10000)
    page.evaluate("() => document.getElementById('publishPlatforms').scrollIntoView({block: 'end'})")
    page.wait_for_function("() => document.getElementById('publishPlatforms').getBoundingClientRect().bottom <= innerHeight + 1", timeout=10000)
    page.wait_for_load_state("networkidle")
    shot(page, "packages")
    page.set_viewport_size(DESKTOP)

    page.evaluate("() => toggleNotificationCenter(true)")
    page.wait_for_function("() => document.querySelectorAll('#notifList .notif-item').length >= 5", timeout=30000)
    page.wait_for_load_state("networkidle")
    shot(page, "notifications")
    context.close()

    context = _context(browser, lang, DESKTOP)
    context.add_init_script(f"({HOME_FAKE})({json.dumps([os.path.join(clips, 'match_01.mp4'), approval])})")
    page = context.new_page()
    _ready(page, url)
    page.evaluate("() => closeVeEditor()")
    page.wait_for_function("() => document.querySelectorAll('#homeProjects img').length === 3 && [...document.querySelectorAll('#homeProjects img')].every(i => i.complete && i.naturalWidth)", timeout=60000)
    page.wait_for_function("() => document.querySelectorAll('#homeRuns > *').length === 3 && !document.getElementById('homeWaiting').hidden", timeout=30000)
    page.wait_for_load_state("networkidle")
    shot(page, "home")
    context.close()

    # 17.11.2026 (2.0): מסך ההקלטה (מחשב עם replay פעיל, ואז קונסולה דרך כרטיס לכידה), המקודד, ואפשרויות "הקלטה ארוכה לשורטס"
    for name, console in (("recording", False), ("recording_console", True)):
        context = _context(browser, lang, {"width": 1440, "height": 1180})
        context.route("**/api/recording/screens/*/picture", lambda route: route.fulfill(
            path=pictures[int(route.request.url.split("/")[-2])], content_type="image/jpeg"))
        context.route("**/api/video_editor/file_thumbnail?*replay_*", lambda route: route.fulfill(path=pictures[0], content_type="image/jpeg"))   # תמונת מסך מצוירת, לא המסך האמיתי
        page = context.new_page()
        _ready(page, url)
        page.evaluate("() => closeVeEditor()")
        page.evaluate(RECORDING_FAKE, [lang == "he", console])
        page.evaluate("() => switchTab('recording')")
        page.wait_for_function("() => document.querySelectorAll('#recImportSource option').length === 5", timeout=30000)
        page.wait_for_function("() => document.getElementById('recMic').value === 'Microphone (USB)'", timeout=30000)
        page.wait_for_function("(c) => document.getElementById('recDeviceFields').hidden === !c", arg=console, timeout=30000)
        if console:
            page.wait_for_function("() => document.getElementById('recConsoleNote').textContent.length > 10", timeout=30000)
        page.wait_for_load_state("networkidle")
        shot(page, name)
        if not console:
            page.set_viewport_size(DESKTOP)
            page.evaluate("() => switchTab('globalsettings')")
            page.wait_for_function("() => document.getElementById('gsEncoderInfo').textContent.includes('HEVC')", timeout=30000)
            page.wait_for_function("() => document.getElementById('gsExportInfo').textContent.includes(':')", timeout=30000)   # נטען אחרי המסך, ומציג את הנתיב
            page.evaluate("() => document.getElementById('gsEncoder').closest('.tc-section').scrollIntoView({block: 'center'})")
            page.wait_for_load_state("networkidle")
            shot(page, "encoders")
            page.evaluate("(folder) => { localStorage.setItem('shortsFolder', folder); switchTab('shorts'); }",
                          os.path.join(os.path.dirname(clips), "Recordings"))
            page.click("#shFiles .short-file", timeout=30000)
            page.select_option("#shLength", "15")
            page.wait_for_function("() => document.querySelectorAll('.short-card').length >= 5", timeout=30000)
            page.wait_for_function("() => [...document.querySelectorAll('.short-card img')].every(i => i.complete && i.naturalWidth)", timeout=60000)
            page.wait_for_load_state("networkidle")
            shot(page, "shorts")
        context.close()

    context = _context(browser, lang, PHONE)
    page = context.new_page()
    _ready(page, url)
    page.evaluate("() => closeVeEditor()")
    page.evaluate(PHONE_FAKE, [lang == "he", approval])
    page.evaluate("() => switchTab('phone')")
    page.wait_for_function("() => document.querySelectorAll('#phoneRuns .phone-run').length > 0", timeout=30000)
    # פריים מהקליף בלי פקדי הנגן - בדפדפן headless הם נשארים עם סמל טעינה
    page.evaluate("() => document.querySelectorAll('video').forEach(v => { v.muted = true; v.controls = false; v.preload = 'auto'; v.currentTime = 1; })")
    page.wait_for_function("() => [...document.querySelectorAll('video')].some(v => v.readyState >= 2 && !v.seeking)", timeout=30000)
    page.wait_for_load_state("networkidle")
    # 30.12.2026: ראש המסך וסופו זה ליד זה, בתמונה רחבה כמו שאר המסכים
    parts = []
    for n in range(2):
        page.evaluate("""(n) => { const all = [document.scrollingElement, ...document.querySelectorAll('*')].filter(el => el.clientHeight > 400 && el.scrollHeight > el.clientHeight + 40 && getComputedStyle(el).overflowY !== 'hidden');
          for (const el of all) el.scrollTop = (el.scrollHeight - el.clientHeight) * n; }""", n)
        page.wait_for_timeout(200)
        parts.append(os.path.join(tmp, f"phone_{lang}_{n}.png"))
        save_picture(page, parts[-1], tmp)
    phones_side_by_side(parts, os.path.join(out_dir, "phone.png"), rtl=lang == "he")
    context.close()


def main():
    parser = argparse.ArgumentParser(description="Regenerate the README screenshots from demo data")
    parser.add_argument("--lang", choices=("en", "he", "both"), default="both")
    parser.add_argument("--out", default=os.path.join(ROOT, "docs", "images"), help="English goes here, Hebrew in <out>/he")
    args = parser.parse_args()

    tmp = tempfile.mkdtemp(prefix="clipforge_screens_")
    for name, var in (("data", "CLIPFORGE_DATA_DIR"), ("workspace", "CLIPFORGE_WORKSPACE_DIR"), ("exports", "CLIPFORGE_EXPORT_DIR")):
        os.makedirs(os.path.join(tmp, name))
        os.environ[var] = os.path.join(tmp, name)
    os.environ["CLIPFORGE_NO_SCHTASKS"] = "1"
    server = None
    try:
        clips, approval = seed(tmp, _ffmpeg())
        pictures = [os.path.join(tmp, f"screen{i}.jpg") for i in (1, 2)]
        for i, picture in enumerate(pictures, 1):
            subprocess.run([_ffmpeg(), "-v", "error", "-ss", "1", "-i", os.path.join(clips, f"match_{i:02d}.mp4"), "-frames:v", "1", "-vf", "scale=480:-2", picture], check=True)
        server, url = start_server()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            for lang in (("en", "he") if args.lang == "both" else (args.lang,)):
                shoot(browser, url, lang, (clips, approval, os.path.realpath(tmp), pictures), args.out if lang == "en" else os.path.join(args.out, "he"))
                print(f"{lang}: {', '.join(SCREENS)} -> {args.out if lang == 'en' else os.path.join(args.out, 'he')}")
            browser.close()
    finally:
        if server is not None:
            server.should_exit = True
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
