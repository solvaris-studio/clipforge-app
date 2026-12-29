// 37-recording-screen.js - מסך "🔴 הקלטה" (16.11.2026, ClipForge 2.0): replay buffer ("שמור את X השניות האחרונות"),
// הקלטה מלאה, מסך / משחק במחשב או קונסולה דרך כרטיס לכידה, ושליטה ב-OBS. נטען רק כשפותחים את המסך
// (LAZY_JS["recording"], lazy-html:recording). 29.12.2026 (2.5): המקור נבחר מתמונות, מקש נקלט בלחיצה, מד עוצמה למיקרופון, וכל
// שינוי נשמר לבד. הכול דרך /api/recording/* (routes/recording.py). מתרענן כל 2 שניות כשגלוי.
let _recTimer = null;
let _recSettings = null;
let _recConsoles = [];
let _recBusy = false;   // פעולה רצה (עצירה של הקלטה ארוכה לוקחת דקות) - הכפתורים כבויים עד שהיא נגמרת

async function loadRecordingScreen() {
  if (!_recTimer) {
    _recTimer = setInterval(() => { if (_recVisible()) refreshRecStatus(); }, 2000);
  }
  const data = await _recGet("/api/recording/settings");
  if (data) {
    _recSettings = data.settings;
    _recConsoles = data.consoles || [];
    document.getElementById("recLoopbackHint").hidden = !!data.loopback;
    _renderRecObsPassword(!!data.obs_password);
    _fillRecConsoles();
    _fillRecForm(_recSettings);
  }
  await Promise.all([loadRecDevices(), loadRecScreens(), refreshRecStatus(), loadRecImportSources()]);
}

function _recVisible() {
  const panel = document.querySelector('[data-tab-panel="recording"]');
  return !document.hidden && panel && !panel.hidden;
}

async function _recGet(url) {
  try {
    const res = await fetch(url);
    return res.ok ? await res.json() : null;
  } catch (e) {
    return null;
  }
}

async function _recPost(url, body) {
  const res = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body || {})});
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "הפעולה נכשלה");
  return data;
}

function _recOptions(select, items, selected, emptyLabel) {
  const options = [new Option(emptyLabel, "")];
  for (const item of items) options.push(new Option(item.label || item.name, item.id || item.name, false, (item.id || item.name) === selected));
  select.replaceChildren(...options);
  if (selected && !items.some((i) => (i.id || i.name) === selected)) {
    select.appendChild(new Option(selected + " (לא מחובר)", selected, false, true));
  }
}

function _fillRecConsoles() {
  _recOptions(document.getElementById("recConsole"), _recConsoles, _recSettings ? _recSettings.console : "", "כרטיס בלי קונסולה מוגדרת");
  recShowConsoleNote();
}

function recShowConsoleNote() {
  const id = document.getElementById("recConsole").value;
  const profile = _recConsoles.find((c) => c.id === id);
  document.getElementById("recConsoleNote").textContent = profile ? profile.note : "";
}

async function loadRecDevices(refresh) {
  const devices = await _recGet("/api/recording/devices" + (refresh ? "?refresh=1" : ""));   // refresh: גם מודדים את הכרטיס מחדש
  if (!devices || !_recSettings) return;
  const s = refresh ? {..._recSettings, ..._readRecDevices()} : _recSettings;   // רענון לא מוחק בחירה שעוד לא נשמרה
  _recOptions(document.getElementById("recDeviceVideo"), devices.video, s.device_video, "בחר כרטיס");
  _recOptions(document.getElementById("recDeviceAudio"), devices.audio, s.device_audio, "בלי שמע מהכרטיס");
  _recOptions(document.getElementById("recMic"), devices.audio, s.mic, "בלי מיקרופון");
  _recOptions(document.getElementById("recFacecam"), devices.video, s.facecam, "בלי מצלמה");
  _renderRecSources();
}

// --- מה מקליטים: כרטיס לכל מסך (תמונה, שם, גודל) וכרטיס אחד לקונסולה ---
let _recScreens = [];

async function loadRecScreens() {
  _recScreens = ((await _recGet("/api/recording/screens")) || {}).screens || [];
  _renderRecSources();
}

function _recScreenName(screen) {
  return screen.primary ? "המסך הראשי" : `מסך ${screen.index + 1}`;
}

function _recSourceCard(picture, name, detail, chosen, choose) {
  const card = document.createElement("button"), title = document.createElement("b"), note = document.createElement("span");
  card.type = "button";
  card.className = "rec-source";
  card.setAttribute("role", "radio");
  card.setAttribute("aria-checked", String(chosen));
  card.tabIndex = chosen ? 0 : -1;
  title.textContent = name;
  note.textContent = detail;
  card.append(picture, title, note);
  card.onclick = () => { choose(); recFormChanged(); _renderRecSources(); recSaveSoon(); document.querySelector('.rec-source[aria-checked="true"]').focus(); };
  return card;
}

function _recSourceIcon(text) {
  return Object.assign(document.createElement("span"), {className: "rec-picture", textContent: text});
}

function _recPicture(index) {
  const box = _recSourceIcon("🖥️");
  const img = Object.assign(document.createElement("img"), {alt: "", src: `/api/recording/screens/${index}/picture`});
  img.onerror = () => img.remove();
  box.append(img);
  return box;
}

const _recPictures = new Map();   // תמונה אחת לכל מסך בכל פתיחה, לא בכל ציור מחדש

function _renderRecSources() {
  const box = document.getElementById("recSources"), source = document.getElementById("recSource"), number = document.getElementById("recScreen");
  const chosen = Number(number.value);
  const screens = _recScreens.some((s) => s.index === chosen) ? _recScreens : [..._recScreens, {index: chosen, primary: chosen === 0}];
  const cards = screens.map((screen) => {
    if (!_recPictures.has(screen.index)) _recPictures.set(screen.index, _recPicture(screen.index));
    const size = !screen.width ? "משחק או כל חלון" : screen.hz ? `${screen.width}×${screen.height}, ${screen.hz} הרץ` : `${screen.width}×${screen.height}`;
    return _recSourceCard(_recPictures.get(screen.index), _recScreenName(screen), size, source.value === "screen" && screen.index === chosen,
      () => { source.value = "screen"; number.value = screen.index; });
  });
  const card = document.getElementById("recDeviceVideo").value || (_recSettings && _recSettings.device_video);
  cards.push(_recSourceCard(_recSourceIcon("🎮"), "קונסולה", card || "דרך כרטיס לכידה", source.value === "device", () => { source.value = "device"; }));
  box.replaceChildren(...cards);
}

document.getElementById("recSources").addEventListener("keydown", (e) => {
  const step = {ArrowLeft: 1, ArrowDown: 1, ArrowRight: -1, ArrowUp: -1}[e.key];
  if (!step) return;
  e.preventDefault();
  const cards = [...document.querySelectorAll(".rec-source")];
  const next = document.dir === "ltr" && e.key.length > 7 ? -step : step;
  cards[(cards.indexOf(document.activeElement) + next + cards.length) % cards.length].click();
});

// --- מקש קיצור: לוחצים על השדה ואז על המקשים. השמות כמו בספריית keyboard של השרת ---
const _REC_KEYS = {Space: "space", Insert: "insert", Delete: "delete", Home: "home", End: "end", PageUp: "page up", PageDown: "page down",
  ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right"};

function _recKeyName(code) {
  const plain = /^(?:Key([A-Z])|Digit([0-9])|(F[0-9]{1,2}))$/.exec(code);
  return plain ? (plain[1] || plain[2] || plain[3]).toLowerCase() : _REC_KEYS[code];
}

function _recCaptureKey(e) {
  const input = e.target, note = document.getElementById("recKeyNote");
  if (e.key === "Tab") return;
  e.preventDefault();
  e.stopPropagation();
  if (e.key === "Escape") { input.blur(); return; }
  const key = _recKeyName(e.code);
  if (!key) {
    if (!["Control", "Alt", "Shift", "Meta"].includes(e.key)) note.textContent = "המקש הזה לא נתמך. נסה אות, ספרה או F1 עד F12.";
    return;
  }
  const held = [e.ctrlKey && "ctrl", e.altKey && "alt", e.shiftKey && "shift"].filter(Boolean);
  if (!held.length && !/^f\d+$/.test(key)) { note.textContent = "הוסף Ctrl, Alt או Shift, כדי שהמקש לא יופעל בזמן הקלדה."; return; }
  const combo = [...held, key].join("+");
  if ([...document.querySelectorAll(".rec-key")].some((other) => other !== input && other.value === combo)) { note.textContent = "המקשים האלה כבר בשימוש כאן."; return; }
  input.value = combo;
  note.textContent = "המקש נשמר.";
  input.blur();
  recSaveSoon();
}

for (const input of document.querySelectorAll(".rec-key")) {
  input.addEventListener("keydown", _recCaptureKey);
  input.addEventListener("focus", () => { document.getElementById("recKeyNote").textContent = "לחץ עכשיו על המקשים. Esc מבטל."; });
}

// --- מד עוצמה למיקרופון: השרת שולח ערך ב-dB בכל עשירית שנייה, עד שסוגרים ---
let _recMeterAbort = null;

function recStopMeter() {
  if (_recMeterAbort) _recMeterAbort.abort();
  _recMeterAbort = null;
  document.getElementById("recMeter").hidden = true;
  document.getElementById("recMeterBtn").setAttribute("aria-pressed", "false");
  document.getElementById("recMeterBtn").textContent = "בדוק עוצמה";
}

function _recShowLevel(db) {
  const meter = document.getElementById("recMeter");
  meter.setAttribute("aria-valuenow", String(db));
  meter.style.setProperty("--level", String(Math.max(0, Math.min(1, (db + 60) / 60))));
  meter.dataset.state = db > -3 ? "loud" : db > -45 ? "good" : "quiet";
  document.getElementById("recMeterNote").textContent = {loud: "חזק מדי, השמע ייחתך. הנמך את המיקרופון.", good: "העוצמה טובה.", quiet: "כמעט לא שומעים. דבר, או הגבר את המיקרופון."}[meter.dataset.state];
}

async function recToggleMeter() {
  const wasOn = !!_recMeterAbort, mic = document.getElementById("recMic").value, note = document.getElementById("recMeterNote");
  recStopMeter();
  note.textContent = "";
  if (wasOn) return;
  if (!mic) { note.textContent = "בחר מיקרופון קודם."; return; }
  const abort = _recMeterAbort = new AbortController();
  const button = document.getElementById("recMeterBtn");
  button.setAttribute("aria-pressed", "true");
  button.textContent = "עצור בדיקה";
  note.textContent = "פותח את המיקרופון";
  let heard = false;
  try {
    const res = await fetch("/api/recording/mic_level", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({mic}), signal: abort.signal});
    if (!res.ok) throw new Error((await res.json()).error);
    const reader = res.body.getReader(), decoder = new TextDecoder();
    for (let part = await reader.read(); !part.done && _recVisible(); part = await reader.read()) {
      const lines = decoder.decode(part.value).trim().split("\n");
      document.getElementById("recMeter").hidden = false;
      _recShowLevel(Number(lines[lines.length - 1]));
      heard = true;
    }
    if (!heard) note.textContent = "המיקרופון לא נפתח. ייתכן שהוא בשימוש, או שהגישה למיקרופון חסומה בהגדרות הפרטיות של Windows.";
  } catch (e) {
    if (e.name !== "AbortError") note.textContent = e.message;
  }
  if (_recMeterAbort === abort) recStopMeter();
}

function _fillRecForm(s) {
  const fill = (id, value) => { const el = document.getElementById(id); if (el !== document.activeElement) el.value = value; };   // לא דורסים שדה שמקלידים בו
  fill("recEngine", s.engine);
  fill("recSource", s.source);
  fill("recScreen", s.screen_index);
  document.getElementById("recGameAudio").checked = s.game_audio;
  fill("recCardPrefer", s.card_prefer);
  fill("recCodec", s.codec);
  fill("recFps", s.fps);
  fill("recQuality", s.quality);
  fill("recReplaySeconds", s.replay_seconds);
  fill("recHotkeySave", s.hotkey_save_replay);
  fill("recHotkeyRecord", s.hotkey_toggle_record);
  fill("recHotkeyMark", s.hotkey_mark_moment);
  recFormChanged();
  _renderRecSources();
}

function recFormChanged() {
  const obs = document.getElementById("recEngine").value === "obs";
  const device = document.getElementById("recSource").value === "device";
  document.getElementById("recFfmpegFields").hidden = obs;
  document.getElementById("recScreenFields").hidden = device;
  document.getElementById("recAdvancedSummary").textContent = obs ? "OBS" : `${document.getElementById("recCodec").value.toUpperCase()}, ${document.getElementById("recFps").value} FPS`;
  document.getElementById("recDeviceFields").hidden = !device;
  document.getElementById("recObsSection").hidden = !obs;
  if (obs) loadRecScenes();
}

// רשימות ההתקנים מגיעות אחרי כמה שניות (ffmpeg). רשימה שעוד ריקה - הערך השמור, אחרת "שמור" היה מוחק את הכרטיס והמיקרופון
function _readRecDevices() {
  const read = (id, key) => { const el = document.getElementById(id); return el.options.length ? el.value : _recSettings[key]; };
  return {device_video: read("recDeviceVideo", "device_video"), device_audio: read("recDeviceAudio", "device_audio"),
    mic: read("recMic", "mic"), facecam: read("recFacecam", "facecam")};
}

function _readRecForm() {
  const value = (id) => document.getElementById(id).value;
  return {
    engine: value("recEngine"), source: value("recSource"), screen_index: Number(value("recScreen")),
    game_audio: document.getElementById("recGameAudio").checked, console: value("recConsole"), card_prefer: value("recCardPrefer"),
    ..._readRecDevices(), codec: value("recCodec"), fps: Number(value("recFps")), quality: Number(value("recQuality")),
    replay_seconds: Number(value("recReplaySeconds")), hotkey_save_replay: value("recHotkeySave"),
    hotkey_toggle_record: value("recHotkeyRecord"), hotkey_mark_moment: value("recHotkeyMark"),
  };
}

let _recSaveTimer = 0;

function recSaveSoon() {
  clearTimeout(_recSaveTimer);
  _recSaveTimer = setTimeout(saveRecSettings, 400);
}

async function saveRecSettings() {
  clearTimeout(_recSaveTimer);
  _recSaveTimer = 0;
  if (!_recSettings) return uiToast("ההגדרות עוד לא נטענו. נסה שוב בעוד רגע", "warn");
  try {
    const data = await _recPost("/api/recording/settings", _readRecForm());
    _recSettings = data.settings;
    if (_recSettings.engine === "obs") loadRecScenes();
    if (!_recSaveTimer) _fillRecForm(_recSettings);   // השרת תיקן ערך חורג; שינוי חדש שעוד מחכה לא נדרס
  } catch (e) {
    uiToast(e.message, "warn");
  }
}

const REC_BUTTONS = ["recReplayStart", "recReplaySave", "recReplayStop", "recRecordStart", "recMark", "recRecordStop"];

async function recAction(action) {
  if (_recBusy) return;
  _recBusy = true;
  for (const id of REC_BUTTONS) document.getElementById(id).disabled = true;
  let status = null;
  try {
    status = await _recPost(`/api/recording/${action}`);
    if (action === "replay/save") uiToast("הקליפ נשמר", "ok");
    if (action === "record/mark") uiToast("הרגע סומן", "ok");
  } catch (e) {
    uiToast(e.message, "warn");
  }
  _recBusy = false;
  if (status) _renderRecStatus(status);
  else refreshRecStatus();
}

// 28.12.2026 (2.5): בדיקה לפני הקלטה (utils/capture/precheck.py) - מה תקין, מה לא, ומה לעשות
const REC_CHECK_ICONS = {ok: "✅", warn: "⚠️", fail: "❌"};

async function runRecCheck() {
  const button = document.getElementById("recCheck"), box = document.getElementById("recChecks");
  button.disabled = true;
  box.hidden = false;
  box.textContent = "בודק את ההתקנים. זה לוקח כמה שניות";
  try {
    const checks = (await _recPost("/api/recording/check")).checks;
    box.replaceChildren(...checks.map((check) => {
      const row = document.createElement("div"), text = document.createElement("div");
      row.className = `rec-check ${check.state}`;
      row.append(Object.assign(document.createElement("span"), {textContent: REC_CHECK_ICONS[check.state]}), text);
      text.append(Object.assign(document.createElement("div"), {textContent: check.text}));
      if (check.fix) text.append(Object.assign(document.createElement("div"), {className: "hint u-block", textContent: check.fix}));
      return row;
    }));
    if (checks.every((check) => check.state === "ok")) uiToast("הכול מוכן להקלטה", "ok");
  } catch (e) {
    box.textContent = e.message;
  }
  button.disabled = false;
}

async function refreshRecStatus() {
  const status = await _recGet("/api/recording/status");
  if (status) _renderRecStatus(status);
}

function _renderRecStatus(s) {
  const box = document.getElementById("recStatus");
  if (!box) return;
  box.replaceChildren();
  const line = (text, className) => {
    const div = document.createElement("div");
    div.textContent = text;
    if (className) div.className = className;
    box.appendChild(div);
  };
  document.getElementById("recTitle").textContent = s.recording ? "מקליט עכשיו" : s.finishing ? "שומר את ההקלטה" : s.replay ? "שומר רגעים אחרונים" : "מוכן להקלטה";
  document.getElementById("recTitle").classList.toggle("rec-live", !!(s.recording || s.replay));
  if (s.recording && s.marks) line(`📍 סומנו ${s.marks} רגעים`);
  if (s.replay && s.replay_buffered_seconds != null) line(`${s.replay_buffered_seconds} שניות בזיכרון`);
  if (s.hotkeys) line("⌨️ מקשי הקיצור פעילים");
  if (s.notice) line("ℹ️ " + s.notice);
  if (s.error) line("⚠️ " + s.error, "rec-error");
  _renderRecImport(s.import || {});
  _renderRecLast(s.last_saved);
  const locked = !!(s.recording || s.replay || s.finishing);
  document.getElementById("recForm").inert = locked;
  document.getElementById("recLocked").hidden = !locked;
  const show = (id, on) => { const button = document.getElementById(id); button.hidden = !on; button.disabled = _recBusy || !on; };
  show("recReplayStart", !s.replay);
  show("recReplaySave", !!s.replay);
  show("recReplayStop", !!s.replay);
  show("recRecordStart", !s.recording);
  show("recMark", !!s.recording);
  show("recRecordStop", !!s.recording);
}

let _recLastPath = "";

function _renderRecLast(path) {
  document.getElementById("recLast").hidden = !path;
  if (!path || path === _recLastPath) return;
  _recLastPath = path;
  document.getElementById("recLastName").textContent = path.split(/[\\/]/).pop();
  document.getElementById("recLastPicture").src = "/api/video_editor/file_thumbnail?size=card&path=" + encodeURIComponent(path);
}

function recEditLast() {
  openProject(_recLastPath.replace(/[\\/][^\\/]*$/, ""));
}

async function recOpenLastFolder() {
  try {
    await _recPost("/api/open_folder", {path: _recLastPath});
  } catch (e) {
    uiToast(e.message, "warn");
  }
}

// 18.11.2026: סיסמת ה-WebSocket של OBS נשמרת מכאן לכספת של Windows (routes/recording.py). הדפדפן יודע רק אם יש סיסמה שמורה.
function _renderRecObsPassword(saved) {
  document.getElementById("recObsPasswordState").textContent = saved ? "יש סיסמה שמורה" : "עדיין לא נשמרה סיסמה";
}

async function saveRecObsPassword() {
  const input = document.getElementById("recObsPassword");
  if (!input.value) {
    uiToast("הדבק כאן את הסיסמה מ-OBS", "warn");
    return;
  }
  try {
    await _recPost("/api/recording/obs/password", {password: input.value});
    input.value = "";
    _renderRecObsPassword(true);
    uiToast("הסיסמה נשמרה", "ok");
    loadRecScenes();
  } catch (e) {
    uiToast(e.message, "warn");
  }
}

async function loadRecScenes() {
  const box = document.getElementById("recScenes");
  if (_recSettings && _recSettings.engine !== "obs") {   // OBS נבחר אבל עוד לא נשמר - השרת עדיין על המנוע המובנה
    box.textContent = "מתחבר ל-OBS";
    return;
  }
  const res = await fetch("/api/recording/obs/scenes").catch(() => null);
  const data = res ? await res.json().catch(() => ({})) : {};
  box.replaceChildren();
  if (!res || !res.ok) {
    box.textContent = data.error || "אין חיבור ל-OBS";
    return;
  }
  for (const scene of data.scenes || []) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = scene;
    button.className = scene === data.current ? "rec-scene active" : "rec-scene";
    button.onclick = async () => {
      try {
        await _recPost("/api/recording/obs/scene", {scene});
        loadRecScenes();
      } catch (e) {
        uiToast(e.message, "warn");
      }
    };
    box.appendChild(button);
  }
}

// 16.11.2026: ייבוא מקונסולה / תוכנת הקלטה (utils/capture/import_presets.py, importer.py)
async function loadRecImportSources() {
  const data = await _recGet("/api/recording/import/sources");
  const select = document.getElementById("recImportSource");
  if (!data || !select) return;
  const sources = data.sources || [];
  select.replaceChildren(...sources.map((s) => new Option(`${s.label} - ${s.new} חדשים`, s.id)));
  document.getElementById("recImportBtn").disabled = !sources.length;
  if (!sources.length) document.getElementById("recImportStatus").textContent = "לא נמצאו קליפים של תוכנת הקלטה או קונסולה. חבר את הכונן ונסה שוב.";
}

async function startRecImport() {
  try {
    _renderRecStatus(await _recPost("/api/recording/import", {source: document.getElementById("recImportSource").value}));
  } catch (e) {
    uiToast(e.message, "warn");
  }
}

function _renderRecImport(state) {
  const box = document.getElementById("recImportStatus");
  if (!box || !state.label) return;
  if (state.error) box.textContent = "⚠️ " + state.error;
  else if (state.running) box.textContent = `📥 מייבא מ-${state.label}: ${state.done}/${state.total}`;
  else box.textContent = `✅ יובאו ${state.done} קליפים מ-${state.label} לתיקיית ה-Import`;
  document.getElementById("recImportBtn").disabled = !!state.running;
}
