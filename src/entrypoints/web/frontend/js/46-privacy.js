// 46-privacy.js - 28.12.2026 (2.5): חלון "טשטוש פרטיות" (utils/media/privacy_blur.py). הנגן מציג את המקור עם האזורים שסומנו
// ועם הפנים שזוהו; גרירה על התמונה מוסיפה אזור. האזורים נשמרים ב-veBlurRegions (לכל הקבצים, או לקליפ אחד במצב עריכת קליפ).
// שמירה מסמנת את הקובץ כ"נבדק", והרצה עם פנים לא בדוקות שואלת קודם (privacyRunCheck). נטען בלחיצה - bundle "privacy"

let _pvFile = "";
let _pvRegions = [];
let _pvFaces = [];
let _pvHold = 0.5;
let _pvSelected = -1;
let _pvSets = {};

const _pvChecked = new Set();
const _pvId = (file) => `${state.folder}|${file}`;
const _pvEl = (id) => document.getElementById(id);

function _pvFaceAt(track, t) {
  if (t < track[0][0] - _pvHold || t > track[track.length - 1][0] + _pvHold) return null;
  let found = track[0];
  for (const point of track) { if (point[0] <= t) found = point; else break; }
  return found.slice(1);
}

function _pvDraw() {
  const layer = _pvEl("privacyBoxes"), video = _pvEl("privacyVideo"), t = video.currentTime;
  layer.replaceChildren();
  const box = (x, y, w, h, className, label) => {
    const el = Object.assign(document.createElement("div"), {className, title: label || ""});
    Object.assign(el.style, {left: `${x * 100}%`, top: `${y * 100}%`, width: `${w * 100}%`, height: `${h * 100}%`});
    layer.appendChild(el);
  };
  for (const track of _pvFaces) { const face = _pvFaceAt(track, t); if (face) box(...face, "privacy-face"); }
  _pvRegions.forEach((r, i) => {
    if (t >= (r.start || 0) && t <= (r.end ?? Infinity)) box(r.x, r.y, r.w, r.h, "privacy-region" + (i === _pvSelected ? " selected" : ""), `${i + 1}`);
  });
  _pvEl("privacyTime").textContent = _veFormatTime(Math.round(t * 10) / 10);
  const seek = _pvEl("privacySeek");
  seek.max = String(video.duration || 0);
  if (document.activeElement !== seek) seek.value = String(t);
}

function _pvRenderList() {
  const list = _pvEl("privacyList");
  list.replaceChildren();
  if (!_pvRegions.length) list.append(Object.assign(document.createElement("div"), {className: "hint", textContent: "עוד אין אזורים. גרור מלבן על התמונה כדי להסתיר מה שבתוכו."}));
  _pvRegions.forEach((region, i) => {
    const row = Object.assign(document.createElement("div"), {className: "ve-row u-wrap privacy-row" + (i === _pvSelected ? " selected" : "")});
    const pick = Object.assign(document.createElement("button"), {type: "button", textContent: `אזור ${i + 1}`});
    pick.setAttribute("aria-pressed", String(i === _pvSelected));
    pick.addEventListener("click", () => { _pvSelected = i; if (region.start) _pvEl("privacyVideo").currentTime = region.start; _pvRefresh(); });
    const inputs = {};
    const time = (key, label, empty) => {
      const input = Object.assign(document.createElement("input"), {type: "text", value: region[key] ? _veFormatTime(region[key]) : "", placeholder: empty, dir: "ltr", className: "privacy-time"});
      input.setAttribute("aria-label", `${label} ${i + 1}`);
      input.addEventListener("change", () => {
        const seconds = _veParseTimeText(input.value);
        if (seconds > 0) region[key] = seconds; else delete region[key];
        if (region.end !== undefined && region.end <= (region.start || 0)) {
          delete region.end;
          inputs.end.value = "";
          uiToast("זמן הסיום חייב להיות אחרי ההתחלה. האזור מוסתר עד סוף הסרטון.", "warn");
        }
        input.value = region[key] ? _veFormatTime(region[key]) : "";
        _pvDraw();                                       // בלי לבנות את הרשימה מחדש: המעבר לשדה הבא היה נעלם באמצע
      });
      return (inputs[key] = input);
    };
    const remove = Object.assign(document.createElement("button"), {type: "button", textContent: "✕"});
    remove.setAttribute("aria-label", `מחק אזור ${i + 1}`);
    remove.addEventListener("click", () => { _pvRegions.splice(i, 1); _pvSelected = -1; _pvRefresh(); });
    const from = Object.assign(document.createElement("span"), {textContent: "מ-"}), to = Object.assign(document.createElement("span"), {textContent: "עד"});
    row.append(pick, from, time("start", "התחלה של אזור", "0:00"), to, time("end", "סיום של אזור", "הסוף"), remove);
    list.append(row);
  });
}

function _pvRefresh() { _pvRenderList(); _pvDraw(); }

function _pvRenderSets() {
  const select = _pvEl("privacySets");
  select.replaceChildren(Object.assign(document.createElement("option"), {value: "", textContent: "ערכה שמורה..."}));
  for (const name of Object.keys(_pvSets).sort()) select.append(Object.assign(document.createElement("option"), {value: name, textContent: name}));
  _pvEl("privacySetDelete").disabled = true;
}

async function _pvPost(url, body) {
  const resp = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || "הפעולה נכשלה");
  return data;
}

async function _pvLoadFaces() {
  const file = _pvFile, status = _pvEl("privacyStatus");
  _pvFaces = [];
  if (!_veIsChecked("veBlurFaces")) { status.textContent = "טשטוש הפנים כבוי. מסתירים רק את האזורים שמסומנים כאן."; return; }
  status.textContent = "מחפש פנים בסרטון...";
  try {
    const resp = await fetch(`/api/video_editor/privacy_faces?folder=${encodeURIComponent(state.folder)}&file=${encodeURIComponent(file)}`);
    const data = await resp.json();
    if (_pvFile !== file) return;
    if (!resp.ok) throw new Error(data.error || "הפעולה נכשלה");
    _pvFaces = data.faces;
    _pvHold = data.hold;
    status.textContent = _pvFaces.length ? `נמצאו ${_pvFaces.length} רצפים של פנים. נגן ובדוק: מה שהזיהוי פספס, סמן ידנית.` : "לא נמצאו פנים. נגן ובדוק, ומה שצריך להסתיר סמן ידנית.";
    _pvEl("privacySave").disabled = false;
  } catch (e) {
    if (_pvFile === file) status.textContent = e.message;
  }
  _pvDraw();
}

// זיהוי פנים יכול לפספס: לפני ייצוא עם טשטוש פנים, קליפים שלא נבדקו בחלון מקבלים שאלה. false = לא להריץ
async function privacyRunCheck(options) {
  let files = options.only_files || [];
  if (!files.length) files = [..._pvEl("vePreviewFile").options].map(option => option.value).filter(Boolean);
  const waiting = files.filter(file => !_pvChecked.has(_pvId(file)));
  if (files.length && !waiting.length) return true;
  const go = await veConfirm(`טשטוש הפנים פועל, ו-${waiting.length} קליפים עוד לא נבדקו.\nהזיהוי יכול לפספס פנים, ומה שהתפספס יופיע בסרטון.`,
    {okLabel: "הרץ בלי לבדוק", cancelLabel: "בדוק קודם", danger: true});
  if (!go && waiting.length) showPrivacyDialog(waiting[0]);
  return go;
}

async function showPrivacyDialog(file) {
  _pvFile = file;
  _pvRegions = _veParseRangesText(_veValue("veBlurRegions")).map(region => ({...region}));
  _pvSelected = -1;
  _pvEl("privacyName").textContent = file;
  _pvEl("privacyScope").textContent = _veTimeScope === "clip" ? "האזורים נשמרים לקליפ הזה בלבד." : "האזורים נשמרים לכל הקבצים.";
  _pvEl("privacyModalBg").classList.add("show");
  _pvEl("privacySave").disabled = _veIsChecked("veBlurFaces");     // עם פנים: שומרים אחרי שרואים מה זוהה
  _pvEl("privacyVideo").src = "/api/video_editor/source_stream?folder=" + encodeURIComponent(state.folder) + "&file=" + encodeURIComponent(file);
  _pvRefresh();
  _pvLoadFaces();
  try {
    const data = await (await fetch("/api/video_editor/privacy_sets")).json();
    _pvSets = data.sets || {};
  } catch (e) { _pvSets = {}; }
  _pvRenderSets();
}

function closePrivacyDialog() {
  _pvEl("privacyModalBg").classList.remove("show");
  const video = _pvEl("privacyVideo");
  video.pause();
  video.removeAttribute("src");
  video.load();
  _pvFile = "";
}

{
  const video = _pvEl("privacyVideo"), stage = _pvEl("privacyBoxes"), seek = _pvEl("privacySeek");
  for (const name of ["loadedmetadata", "seeked", "timeupdate"]) video.addEventListener(name, _pvDraw);
  seek.addEventListener("input", () => { video.pause(); video.currentTime = parseFloat(seek.value) || 0; });
  _pvEl("privacyPlay").addEventListener("click", () => { if (video.paused) video.play().catch(() => {}); else video.pause(); });
  let start = null;
  const point = (e) => {
    const rect = stage.getBoundingClientRect();
    return [Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width)), Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height))];
  };
  stage.addEventListener("pointerdown", (e) => {
    video.pause();
    start = point(e);
    stage.setPointerCapture(e.pointerId);
    _pvRegions.push({x: start[0], y: start[1], w: 0, h: 0});
    _pvSelected = _pvRegions.length - 1;
    e.preventDefault();
  });
  stage.addEventListener("pointermove", (e) => {
    if (!start) return;
    const [x, y] = point(e), round = (v) => Math.round(v * 1e4) / 1e4;
    Object.assign(_pvRegions[_pvSelected], {x: round(Math.min(x, start[0])), y: round(Math.min(y, start[1])), w: round(Math.abs(x - start[0])), h: round(Math.abs(y - start[1]))});
    _pvDraw();
  });
  for (const name of ["pointerup", "pointercancel"]) stage.addEventListener(name, () => {
    if (!start) return;
    start = null;
    const last = _pvRegions[_pvSelected];
    if (last.w < 0.01 || last.h < 0.01) { _pvRegions.splice(_pvSelected, 1); _pvSelected = -1; }     // לחיצה בלי גרירה
    _pvRefresh();
  });
  _pvEl("privacyFind").addEventListener("click", async () => {
    const words = _pvEl("privacyWords").value.split(",").map(w => w.trim()).filter(Boolean), button = _pvEl("privacyFind"), file = _pvFile;
    if (!words.length) { uiToast("כתוב מילה או שם לחיפוש", "warn"); return; }
    button.disabled = true;
    try {
      const data = await _pvPost("/api/video_editor/privacy_words", {folder: state.folder, file, words});
      if (_pvFile !== file) return;
      _pvRegions.push(...data.regions);
      uiToast(data.regions.length ? `נוספו ${data.regions.length} אזורים. בדוק אותם לפני השמירה.` : "המילים לא נמצאו על המסך. זיהוי טקסט יכול לפספס, אז כדאי לבדוק בעין.", data.regions.length ? "ok" : "warn");
      _pvRefresh();
    } catch (e) { uiToast(e.message, "warn"); }
    finally { button.disabled = false; }
  });
  _pvEl("privacySets").addEventListener("change", () => {
    const name = _pvEl("privacySets").value;
    _pvEl("privacySetDelete").disabled = !name;
    if (!name) return;
    _pvRegions.push(...(_pvSets[name] || []).map(region => ({...region})));
    _pvRefresh();
  });
  _pvEl("privacySetSave").addEventListener("click", async () => {
    if (!_pvRegions.length) { uiToast("אין אזורים לשמור", "warn"); return; }
    const name = await vePrompt("שם לערכה, למשל שם המשחק:", {value: _pvEl("privacySets").value});
    if (!name || !name.trim()) return;
    try { _pvSets = (await _pvPost("/api/video_editor/privacy_sets", {name, regions: _pvRegions})).sets; _pvRenderSets(); uiToast("הערכה נשמרה", "ok"); }
    catch (e) { uiToast(e.message, "warn"); }
  });
  _pvEl("privacySetDelete").addEventListener("click", async () => {
    const name = _pvEl("privacySets").value;
    if (!name || !await veConfirm(`למחוק את הערכה "${name}"?`)) return;
    const save = async (regions) => { _pvSets = (await _pvPost("/api/video_editor/privacy_sets", {name, regions})).sets; _pvRenderSets(); };
    const before = _pvSets[name];
    try { await save([]); uiUndoToast(`🗑️ הערכה "${name}" נמחקה`, () => save(before)); }
    catch (e) { uiToast(e.message, "warn"); }
  });
  _pvEl("privacySave").addEventListener("click", () => {
    _veSetFieldValue(_veEl("veBlurRegions"), _pvRegions.length ? JSON.stringify(_pvRegions) : "");
    _pvChecked.add(_pvId(_pvFile));
    _veSyncLayerCards();
    closePrivacyDialog();
  });
  _pvEl("privacyClose").addEventListener("click", closePrivacyDialog);
}
