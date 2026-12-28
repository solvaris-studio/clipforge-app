// 45-crop-path.js - 28.12.2026 (2.5): תיקון המסלול של "חיתוך שעוקב" לקליפ אחד (utils/media/follow_crop.py). הנגן מציג את
// המקור עם המסגרת שתישאר; גרירה שלה מזיזה את כל הקטע שבו היא עומדת, ובאמצע תנועה - מוסיפה נקודה. נשמר ב-veCropPath של
// הקליפ (VE_CLIP_GROUPS.crop_path). נטען בלחיצה הראשונה (openVeCropPath ב-60-editor-workspace.js) - bundle "crop_path"

let _cropKeys = [];
let _cropAuto = [];
let _cropFile = "";
let _cropEdited = false;

function _cropPosition(t) {   // אותו מעבר רך כמו position() בשרת
  if (t <= _cropKeys[0][0]) return _cropKeys[0][1];
  for (let i = 1; i < _cropKeys.length; i++) {
    const [ta, xa] = _cropKeys[i - 1], [tb, xb] = _cropKeys[i];
    if (t < tb) { const p = (t - ta) / (tb - ta); return xa + (xb - xa) * p * p * (3 - 2 * p); }
  }
  return _cropKeys[_cropKeys.length - 1][1];
}

// הקטע שבו המסגרת עומדת בזמן t: [אינדקס ראשון, אינדקס אחרון], או null באמצע תנועה
function _cropHold(t) {
  const last = _cropKeys.length - 1;
  let i = 0;
  while (i < last && _cropKeys[i + 1][0] <= t) i++;
  if (t > _cropKeys[0][0] && i < last && _cropKeys[i][1] !== _cropKeys[i + 1][1] && t > _cropKeys[i][0]) return null;
  let from = i, to = i;
  while (from > 0 && _cropKeys[from - 1][1] === _cropKeys[i][1]) from--;
  while (to < last && _cropKeys[to + 1][1] === _cropKeys[i][1]) to++;
  return [from, to];
}

function _cropMoveTo(t, x) {
  x = Math.round(Math.max(0, Math.min(1, x)) * 1e4) / 1e4;
  const hold = _cropHold(t);
  if (hold) for (let i = hold[0]; i <= hold[1]; i++) _cropKeys[i] = [_cropKeys[i][0], x];
  else {
    _cropKeys.push([Math.round(t * 1000) / 1000, x]);
    _cropKeys.sort((a, b) => a[0] - b[0]);
  }
  _cropEdited = true;
  _cropDraw();
}

function _cropAspect() {
  const format = VE_COMPOSITES.format.read();
  if (format === "custom") return (parseFloat(_veValue("veCustomWidth")) || 1080) / (parseFloat(_veValue("veCustomHeight")) || 1920);
  const [w, h] = VE_LIVE_ASPECTS[format] || VE_LIVE_ASPECTS["9:16"];   // "גם וגם" - הפלט האנכי הוא זה שנחתך
  return w / h;
}

function _cropDraw() {
  const video = document.getElementById("cropPathVideo"), frame = document.getElementById("cropPathFrame");
  if (!_cropKeys.length || !video.videoWidth) return;
  const share = Math.min(1, _cropAspect() * video.videoHeight / video.videoWidth);
  const center = Math.max(share / 2, Math.min(1 - share / 2, _cropPosition(video.currentTime)));
  frame.style.width = `${share * 100}%`;
  frame.style.left = `${(center - share / 2) * 100}%`;
  frame.setAttribute("aria-valuenow", String(Math.round(center * 100)));
  frame.hidden = false;
  document.getElementById("cropPathTime").textContent = _veFormatTime(Math.round(video.currentTime * 10) / 10);
  const seek = document.getElementById("cropPathSeek");
  seek.max = String(video.duration || 0);
  if (document.activeElement !== seek) seek.value = String(video.currentTime);
  // קו המסלול: שמאל התמונה למעלה, ימין למטה
  const points = _cropKeys.map(([t, x]) => `${(t / (video.duration || 1) * 100).toFixed(2)},${(x * 24).toFixed(2)}`);
  document.getElementById("cropPathLine").setAttribute("points",
    [`0,${(_cropKeys[0][1] * 24).toFixed(2)}`, ...points, `100,${(_cropKeys[_cropKeys.length - 1][1] * 24).toFixed(2)}`].join(" "));
  document.getElementById("cropPathReset").disabled = !_cropEdited;
}

function _cropSplit() {
  const t = document.getElementById("cropPathVideo").currentTime;
  const hold = _cropHold(t);
  if (!hold) return;
  const x = _cropKeys[hold[0]][1];
  // ההפרש הזעיר הופך את שני החלקים לנפרדים: גרירה של אחד לא מזיזה את השני
  const other = x > 0.5 ? x - 0.0005 : x + 0.0005;
  const end = hold[1] < _cropKeys.length - 1 ? _cropKeys[hold[1]][0] : t + 0.2;
  const after = _cropKeys.slice(hold[1] + 1);
  const before = _cropKeys.slice(0, hold[1] + 1).filter(([time]) => time < t);
  if (!before.length) before.push([0, x]);
  _cropKeys = [...before, [Math.round(t * 1000) / 1000, x], [Math.round((t + 0.1) * 1000) / 1000, other],
    ...(end > t + 0.15 ? [[end, other]] : []), ...after];
  _cropEdited = true;
  _cropDraw();
  uiToast("הקטע פוצל: עכשיו אפשר להזיז את המסגרת מכאן והלאה בלי לשנות את מה שלפני", "ok");
}

async function showCropPath(file) {
  const video = document.getElementById("cropPathVideo"), status = document.getElementById("cropPathStatus");
  const body = document.getElementById("cropPathBody");
  _cropFile = file;
  _cropKeys = [];
  document.getElementById("cropPathFrame").hidden = true;
  document.getElementById("cropPathName").textContent = file;
  document.getElementById("cropPathModalBg").classList.add("show");
  body.hidden = true;
  status.textContent = "מנתח את הסרטון...";
  video.src = "/api/video_editor/source_stream?folder=" + encodeURIComponent(state.folder) + "&file=" + encodeURIComponent(file);
  try {
    const mode = _veIsChecked("veSmartCropFace") ? "face" : "motion";
    const resp = await fetch(`/api/video_editor/crop_path?folder=${encodeURIComponent(state.folder)}&file=${encodeURIComponent(file)}&mode=${mode}`);
    const data = await resp.json();
    if (_cropFile !== file) return;
    if (!resp.ok) throw new Error(data.error || "הפעולה נכשלה");
    _cropAuto = data.keys.length ? data.keys : [[0, 0.5]];
    const saved = _veParseRangesText((_veClipEdits[file] || {}).crop_path);
    _cropEdited = saved.length > 0;
    _cropKeys = (_cropEdited ? saved : _cropAuto).map(key => [...key]);
    status.textContent = data.keys.length ? "גרור את המסגרת כדי לתקן את הקטע שבו היא עומדת." : "לא נמצא אחרי מה לעקוב. אפשר למקם את המסגרת ידנית.";
    body.hidden = false;
    _cropDraw();
  } catch (e) {
    if (_cropFile === file) status.textContent = e.message;
  }
}

function closeCropPath() {
  document.getElementById("cropPathModalBg").classList.remove("show");
  const video = document.getElementById("cropPathVideo");
  video.pause();
  video.removeAttribute("src");
  video.load();
  _cropFile = "";
}

function saveCropPath() {
  setVeClipCropPath(_cropFile, _cropEdited ? _cropKeys : []);
  closeCropPath();
}

{
  const video = document.getElementById("cropPathVideo"), frame = document.getElementById("cropPathFrame");
  const seek = document.getElementById("cropPathSeek");
  for (const name of ["loadedmetadata", "seeked", "timeupdate"]) video.addEventListener(name, _cropDraw);
  seek.addEventListener("input", () => { video.pause(); video.currentTime = parseFloat(seek.value) || 0; });
  document.getElementById("cropPathPlay").addEventListener("click", () => { if (video.paused) video.play().catch(() => {}); else video.pause(); });
  document.getElementById("cropPathSplit").addEventListener("click", _cropSplit);
  document.getElementById("cropPathReset").addEventListener("click", () => {
    _cropKeys = _cropAuto.map(key => [...key]);
    _cropEdited = false;
    _cropDraw();
  });
  document.getElementById("cropPathSave").addEventListener("click", saveCropPath);
  document.getElementById("cropPathClose").addEventListener("click", closeCropPath);
  let grab = null;
  frame.addEventListener("pointerdown", (e) => {
    video.pause();
    grab = {x: e.clientX, center: _cropPosition(video.currentTime), t: video.currentTime};
    frame.setPointerCapture(e.pointerId);
    e.preventDefault();
    frame.focus();
  });
  frame.addEventListener("pointermove", (e) => {
    if (grab) _cropMoveTo(grab.t, grab.center + (e.clientX - grab.x) / video.getBoundingClientRect().width);
  });
  for (const name of ["pointerup", "pointercancel"]) frame.addEventListener(name, () => { grab = null; });
  frame.addEventListener("keydown", (e) => {
    const step = {ArrowLeft: -0.01, ArrowRight: 0.01}[e.key];
    if (!step) return;
    e.preventDefault();
    _cropMoveTo(video.currentTime, _cropPosition(video.currentTime) + step);
  });
}
