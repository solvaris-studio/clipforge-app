// 37-recording-screen.js - מסך "🔴 הקלטה" (16.11.2026, ClipForge 2.0): replay buffer ("שמור את X השניות האחרונות"),
// הקלטה מלאה, מסך / משחק במחשב או קונסולה דרך כרטיס לכידה, ושליטה ב-OBS. נטען רק כשפותחים את המסך
// (LAZY_JS["recording"], lazy-html:recording). הכול דרך /api/recording/* (routes/recording.py). מתרענן כל 2 שניות כשגלוי.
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
  await Promise.all([loadRecDevices(), refreshRecStatus(), loadRecImportSources()]);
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
}

function _fillRecForm(s) {
  document.getElementById("recEngine").value = s.engine;
  document.getElementById("recSource").value = s.source;
  document.getElementById("recScreen").value = s.screen_index;
  document.getElementById("recGameAudio").checked = s.game_audio;
  document.getElementById("recCardPrefer").value = s.card_prefer;
  document.getElementById("recCodec").value = s.codec;
  document.getElementById("recFps").value = s.fps;
  document.getElementById("recQuality").value = s.quality;
  document.getElementById("recReplaySeconds").value = s.replay_seconds;
  document.getElementById("recHotkeySave").value = s.hotkey_save_replay;
  document.getElementById("recHotkeyRecord").value = s.hotkey_toggle_record;
  document.getElementById("recHotkeyMark").value = s.hotkey_mark_moment;
  recFormChanged();
}

function recFormChanged() {
  const obs = document.getElementById("recEngine").value === "obs";
  const device = document.getElementById("recSource").value === "device";
  document.getElementById("recFfmpegFields").hidden = obs;
  document.getElementById("recScreenFields").hidden = device;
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

async function saveRecSettings() {
  if (!_recSettings) return uiToast("ההגדרות עוד לא נטענו. נסה שוב בעוד רגע", "warn");
  try {
    const data = await _recPost("/api/recording/settings", _readRecForm());
    _recSettings = data.settings;
    _fillRecForm(_recSettings);
    uiToast("הגדרות ההקלטה נשמרו", "ok");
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
  if (s.recording) line("🔴 מקליט עכשיו", "rec-live");
  if (s.recording && s.marks) line(`📍 סומנו ${s.marks} רגעים`);
  if (s.replay) line(s.replay_buffered_seconds == null ? "⏺ Replay פועל" : `⏺ Replay פועל - ${s.replay_buffered_seconds} שניות בזיכרון`, "rec-live");
  if (s.finishing) line("💾 שומר את ההקלטה...");
  else if (!s.recording && !s.replay) line("לא מקליט");
  if (s.hotkeys) line("⌨️ מקשי הקיצור פעילים");
  if (s.last_saved) line("💾 נשמר אחרון: " + s.last_saved);
  if (s.notice) line("ℹ️ " + s.notice);
  if (s.error) line("⚠️ " + s.error, "rec-error");
  _renderRecImport(s.import || {});
  document.getElementById("recReplayStart").disabled = _recBusy || !!s.replay;
  document.getElementById("recReplaySave").disabled = _recBusy || !s.replay;
  document.getElementById("recReplayStop").disabled = _recBusy || !s.replay;
  document.getElementById("recRecordStart").disabled = _recBusy || !!s.recording;
  document.getElementById("recMark").disabled = _recBusy || !s.recording;
  document.getElementById("recRecordStop").disabled = _recBusy || !s.recording;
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
    box.textContent = "שמור את ההגדרות כדי להתחבר ל-OBS";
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
