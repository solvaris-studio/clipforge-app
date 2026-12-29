// 32-shorts-screen.js - מסך "Shorts" (2.5): הקלטה ארוכה -> בחירת רגעים -> ייצוא. bundle "shorts", גם ה-HTML (lazy-html:shorts)
// וה-CSS. השרת: routes/moments.py, והרינדור הוא הסקריפט long_to_shorts.py דרך /api/run. התיקייה כאן נפרדת מזו של הסטודיו.
const SHORTS_PRESELECTED = 5;
const SHORTS_MIN = 1, SHORTS_MAX = 180;                 // כמו parse_picks בשרת
const _sh = {step: 1, folder: "", files: [], file: "", data: null, moments: [], picks: {}, run: 0, stopAt: null, playing: null, active: false};

const _shEl = (id) => document.getElementById(id);
const _shUrl = (path, params) => path + "?" + new URLSearchParams({folder: _sh.folder, ...params});
function _shMake(tag, props = {}, ...children) {
  const el = Object.assign(document.createElement(tag), props);
  el.append(...children);
  return el;
}
const _shPicked = () => _sh.moments.filter((m) => m.picked);
const _shAllPicks = () => Object.entries(_sh.picks).filter(([, list]) => list.length);
const _shCount = () => _shAllPicks().reduce((sum, [, list]) => sum + list.length, 0);

function loadShortsScreen() {
  if (_sh.folder) return;                                // חזרה למסך: ממשיכים מאותו שלב
  let saved = "";
  try { saved = localStorage.getItem("shortsFolder") || ""; } catch (e) { /* בלי זיכרון - מתחילים מתיקיית הסטודיו */ }
  _shSetStep(1);
  if (saved || state.folder) shOpenFolder(saved || state.folder);
  else _shRenderFiles();
}

// --- שלב 1: ההקלטה ---

async function shChooseFolder() {
  state.browseTarget = shOpenFolder;
  state.browseMode = "folder";
  await browseTo(_sh.folder || state.folder || "");
  document.getElementById("modalBg").classList.add("show");
}

async function shOpenFolder(folder) {
  const run = ++_sh.run;
  Object.assign(_sh, {folder, files: [], file: "", picks: {}, moments: [], data: null});
  _shSetStep(1);
  uiSkeleton(_shEl("shFiles"), 3);
  _shEl("shFolder").textContent = folder;
  try {
    const resp = await fetch(_shUrl("/api/long_shorts/files", {}));
    const data = await resp.json();
    if (run !== _sh.run) return;
    if (!resp.ok) throw new Error(data.error);
    _sh.files = data.files.map((name) => ({name}));
    try { localStorage.setItem("shortsFolder", folder); } catch (e) { /* לא קריטי */ }
    _shRenderFiles();
    for (let i = 0; i < _sh.files.length; i += 20) {      // אורך ורזולוציה - בנתחים, אחרי שהרשימה כבר מוצגת
      const names = _sh.files.slice(i, i + 20).map((f) => f.name);
      const probed = await fetch("/api/video_editor/probe_batch", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({folder, names})})
        .then((r) => (r.ok ? r.json() : null)).catch(() => null);
      if (run !== _sh.run || !probed) return;
      for (const file of _sh.files) if (probed.files[file.name]) Object.assign(file, probed.files[file.name]);
      for (const card of document.querySelectorAll("#shFiles .short-file")) _shFileFacts(card);
    }
  } catch (e) {
    if (run === _sh.run) _shEl("shFiles").replaceChildren(_shMake("div", {className: "empty-msg", textContent: e.message || "הפעולה נכשלה"}));
  }
}

function _shFileFacts(card) {
  const file = _sh.files.find((f) => f.name === card.dataset.file), picked = (_sh.picks[file.name] || []).length;
  card.querySelector(".output-time").textContent = uiFormatDuration(file.duration);
  card.querySelector(".hint").textContent = [file.height ? file.height + "p" : "", picked ? `${picked} נבחרו` : "", file.mtime ? uiRelativeTime(new Date(file.mtime * 1000)) : ""].filter(Boolean).join(" · ");
}

function _shRenderFiles() {
  const box = _shEl("shFiles");
  if (!_sh.files.length) {
    box.replaceChildren(_shMake("div", {className: "empty-msg", textContent: _sh.folder ? "אין קובצי וידאו בתיקייה." : "בחר תיקייה עם הקלטות ארוכות, ומכל הקלטה אפשר לחתוך כמה Shorts."}));
    return;
  }
  box.replaceChildren(..._sh.files.map((file) => {
    const img = _shMake("img", {alt: "", loading: "lazy", src: "/api/video_editor/file_thumbnail?size=card&path=" + encodeURIComponent(_sh.folder + "/" + file.name)});
    img.onerror = () => img.remove();
    const name = _shMake("strong", {textContent: file.name, title: file.name, dir: "auto"});
    name.dataset.noI18n = "";
    const card = _shMake("button", {type: "button", className: "short-file", onclick: () => shOpenFile(file.name)},
      _shMake("span", {className: "short-picture"}, img, _shMake("span", {className: "output-time", dir: "ltr"})), name, _shMake("span", {className: "hint"}));
    card.dataset.file = file.name;
    _shFileFacts(card);
    return card;
  }));
}

// --- שלב 2: הרגעים ---

function shOpenFile(name) {
  _sh.file = name;
  _shSetStep(2);
  return _shFindMoments();
}

async function _shFindMoments() {
  const run = ++_sh.run, name = _sh.file, saved = _sh.picks[name];
  _sh.moments = [];                                      // לחיצה בזמן החיפוש לא נוגעת ברגעים של החיפוש הקודם
  _shStopPlaying();
  _shEl("shName").textContent = name;
  _shEl("shFacts").textContent = "";
  _shEl("shWave").replaceChildren();
  _shEl("shFound").textContent = "מחפש רגעים...";
  _shEl("shFoundHint").textContent = "";
  uiSkeleton(_shEl("shMoments"), 3);
  _shSyncBar();
  try {
    const resp = await fetch(_shUrl("/api/long_shorts/moments", {file: name, length: _shEl("shLength").value, threshold: _shEl("shThreshold").value}));
    const data = await resp.json();
    if (run !== _sh.run) return;
    if (!resp.ok) throw new Error(data.error || "הפעולה נכשלה");
    _sh.data = data;
    _sh.moments = _shMerge(data, saved);
    _shRenderMoments();
  } catch (e) {
    if (run !== _sh.run) return;
    _shEl("shFound").textContent = "";
    _shEl("shMoments").replaceChildren(_shMake("div", {className: "empty-msg", textContent: e.message}));
  }
}

// רגע שכבר נבחר (ואולי תוקן) מחליף את מה שנמצא באותו מקום. בפעם הראשונה: כל מה שסומן בהקלטה, ועוד החזקים עד SHORTS_PRESELECTED
function _shMerge(data, saved) {
  const marked = new Set(data.marked || []);
  const found = data.moments.filter((m) => !(saved || []).some((s) => s[0] < m[1] && m[0] < s[1]))
    .map(([start, end, peak, score]) => ({start, end, peak, score, marked: marked.has(start), picked: false}));
  const all = [...(saved || []).map(([start, end, peak, score]) => ({start, end, peak, score, marked: marked.has(start), picked: true})), ...found];
  all.sort((a, b) => b.marked - a.marked || b.score - a.score);
  if (!saved) all.forEach((m, i) => { m.picked = m.marked || i < SHORTS_PRESELECTED; });
  return all;
}

function _shRenderMoments() {
  const {data, moments} = _sh, best = Math.max(1, ...moments.map((m) => m.score));
  _shEl("shFacts").textContent = [uiFormatDuration(data.duration), data.height ? data.height + "p" : "", data.mic ? "מיקרופון בערוץ נפרד" : ""].filter(Boolean).join(" · ");
  _shEl("shMoments").replaceChildren(...moments.map((m) => _shCard(m, best)));
  if (!moments.length) {
    _shEl("shMoments").replaceChildren(_shMake("div", {className: "empty-msg", textContent: data.no_audio ? "אין שמע לניתוח" : "לא נמצאו רגעים שבולטים. אפשר להעלות את הרגישות."}));
  }
  _shSyncPicks();
}

function _shCard(moment, best) {
  const img = _shMake("img", {alt: "", loading: "lazy", src: _shUrl("/api/long_shorts/frame", {file: _sh.file, at: moment.peak})});
  img.onerror = () => img.remove();
  const play = _shMake("button", {type: "button", className: "short-picture", title: "נגן את הרגע"}, img,
    _shMake("span", {className: "output-time", dir: "ltr", textContent: "▶ " + uiFormatDuration(moment.end - moment.start)}));
  play.setAttribute("aria-label", `נגן את הרגע ב-${_veFormatTime(moment.peak)}`);
  const pick = _shMake("input", {type: "checkbox", className: "short-pick", checked: moment.picked});
  const power = Math.round(moment.score / best * 100);
  const meter = _shMake("meter", {min: 0, max: 100, value: power});
  meter.setAttribute("aria-label", "עוצמה");
  const time = (key, label) => {
    const input = _shMake("input", {type: "text", className: "short-" + key, dir: "ltr", value: _veFormatTime(moment[key])});
    input.setAttribute("aria-label", label);
    input.onchange = () => {
      const value = _veParseTimeText(input.value);
      moment.bad = {...moment.bad, [key]: value === null};
      if (value !== null) moment[key] = value;
      card.querySelector(".output-time").textContent = "▶ " + uiFormatDuration(moment.end - moment.start);
      _shSyncPicks();
    };
    return input;
  };
  const strength = _shMake("span", {className: "hint", textContent: `עוצמה ${power}`, title: `+${Math.round(moment.score)} dB מעל הממוצע של ההקלטה`});
  const card = _shMake("div", {className: "short-card"}, play,
    _shMake("label", {className: "short-head"}, _shMake("strong", {dir: "ltr", textContent: _veFormatTime(Math.floor(moment.peak))}), pick),
    _shMake("div", {className: "short-power"}, strength, meter),
    _shMake("div", {className: "short-times", dir: "ltr"}, time("start", "התחלה"), "–", time("end", "סיום")));
  if (moment.marked) card.insertBefore(_shMake("span", {className: "short-marked", textContent: "📍 סימנת בהקלטה"}), card.children[2]);
  pick.setAttribute("aria-label", `הרגע ב-${_veFormatTime(moment.peak)}`);
  pick.onchange = () => { moment.picked = pick.checked; _shSyncPicks(); };
  play.onclick = () => _shPlay(moment, play);
  moment.card = card;
  return card;
}

const _shValid = (m) => !(m.bad && (m.bad.start || m.bad.end)) && m.end - m.start >= SHORTS_MIN && m.end - m.start <= SHORTS_MAX;

function _shSyncPicks() {
  const picked = _shPicked();
  for (const m of _sh.moments) {
    m.card.classList.toggle("picked", m.picked);
    m.card.classList.toggle("invalid", m.picked && !_shValid(m));
  }
  _shEl("shFound").textContent = _sh.moments.length ? `נמצאו ${_sh.moments.length} רגעים, ${picked.length} נבחרו` : "";
  _shEl("shFoundHint").textContent = _sh.moments.length ? "מהחזק לחלש" : "";
  _sh.picks[_sh.file] = picked.map((m) => [m.start, m.end, Math.min(m.end, Math.max(m.start, m.peak)), m.score]);
  _shRenderWave();
  _shSyncBar();
}

function shToggleAll() {
  if (!_sh.moments.length) return;   // עוד מחפש, או שלא נמצא כלום
  const all = _sh.moments.every((m) => m.picked);
  for (const m of _sh.moments) {
    m.picked = !all;
    m.card.querySelector(".short-pick").checked = m.picked;
  }
  _shSyncPicks();
}

// גל הקול: מה שנבחר מודגש, רגע שנמצא ולא נבחר - בגוון חלש
function _shRenderWave() {
  const {levels, duration} = _sh.data, box = _shEl("shWave");
  if (box.children.length !== levels.length) {
    box.replaceChildren(...levels.map((level) => { const bar = document.createElement("i"); bar.style.setProperty("--h", level); return bar; }));
  }
  [...box.children].forEach((bar, i) => {
    const from = i / levels.length * duration, to = (i + 1) / levels.length * duration;
    const inside = _sh.moments.filter((m) => m.start < to && from < m.end);
    bar.className = inside.some((m) => m.picked) ? "on" : inside.length ? "near" : "";
  });
}

function _shPlay(moment, holder) {
  const video = _shEl("shVideo"), src = _shUrl("/api/video_editor/source_stream", {file: _sh.file});
  if (_sh.playing === moment && !video.paused) { video.pause(); return; }
  if (video.dataset.src !== src) { video.dataset.src = src; video.src = src; }
  _sh.playing = moment;
  _sh.stopAt = moment.end;
  holder.append(video);
  video.hidden = false;
  video.currentTime = moment.start;
  video.play().catch(() => {});
}

function _shStopPlaying() {
  const video = _shEl("shVideo");
  video.pause();
  video.hidden = true;
  _sh.playing = null;
  _shEl("shScreen").append(video);                       // לפני שהכרטיסים מוחלפים - אחרת הנגן נמחק איתם
}

function shSettingChanged(lengthChanged) {
  if (lengthChanged) delete _sh.picks[_sh.file];         // אורך חדש = חלונות חדשים; הבחירה הישנה הייתה נשארת באורך הקודם
  _shFindMoments();
}

// --- שלב 3: הייצוא ---

function _shRenderExport() {
  _shEl("shExportList").replaceChildren(..._shAllPicks().map(([file, list]) => {
    const name = _shMake("strong", {textContent: file, dir: "auto"});
    name.dataset.noI18n = "";
    return _shMake("li", {}, name, _shMake("span", {className: "hint", dir: "ltr", textContent: list.map(([start, end]) => `${_veFormatTime(Math.floor(start))}–${_veFormatTime(Math.floor(end))}`).join(", ")}));
  }));
}

async function shRun() {
  const script = (state.scripts || []).find((s) => s.id.endsWith("long_to_shorts.py"));
  if (!script || state.running) { uiToast("כבר יש ריצה פעילה - המתן לסיומה או עצור אותה.", "warn"); return; }
  const on = (id) => _shEl(id).getAttribute("aria-pressed") === "true";
  _shSetRunning(true);
  _shEl("shStatus").textContent = "⏳ מתחיל...";
  try {
    const resp = await fetch("/api/run", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({
      script: script.id, folder: _sh.folder, ls_mic: _shEl("shMic").value, ls_punch: on("shPunch"), ls_slowmo: on("shSlowmo"),
      ls_face: on("shFace"), ls_follow: on("shFollow"), ls_moments: Object.fromEntries(_shAllPicks())})});
    const data = await resp.json();
    if (!resp.ok || data.error) throw new Error(data.error || "ההרצה נכשלה");
    state.running = true;
    updateRunEnabled();
    uiMarkRunOwner("shorts", "🚀 Shorts");
  } catch (e) {
    _shSetRunning(false);
    _shEl("shStatus").textContent = "❌ " + e.message;
  }
}

function _shSetRunning(active) {
  _sh.active = active;
  const bar = _shEl("shProgress");
  bar.hidden = !active;
  bar.removeAttribute("value");                          // עד ה-Short הראשון - פס בלי אחוז
  _shEl("shStop").hidden = !active;
  _shEl("shDone").hidden = true;
  _shSyncBar();
}

document.addEventListener("cf-progress", (e) => {
  if (!_sh.active) return;
  if (e.detail.pct) _shEl("shProgress").value = e.detail.pct;
  _shEl("shStatus").textContent = `מרנדר ${e.detail.pct}%`;
});

document.addEventListener("cf-finished", (e) => {
  if (!_sh.active) return;
  _shSetRunning(false);
  _shEl("shDone").hidden = !e.detail.success;
  _shEl("shStatus").textContent = e.detail.success ? "✅ ה-Shorts מוכנים" : "❌ ההרצה נכשלה - פרטים בלוג של מסך הסקריפטים.";
});

function shShowOutputs() {
  switchTab("outputs");
}

// --- השלבים והסרגל התחתון ---

function _shSetStep(step) {
  if (_sh.step === 2 && step !== 2) _shStopPlaying();
  _sh.step = step;
  for (const item of document.querySelectorAll("#shSteps > li")) {
    const n = Number(item.dataset.step);
    item.classList.toggle("done", n < step);
    if (n === step) item.setAttribute("aria-current", "step"); else item.removeAttribute("aria-current");
    item.querySelector("b").textContent = n < step ? "✓" : n;
  }
  for (const n of [1, 2, 3]) _shEl("shStep" + n).hidden = n !== step;
  if (step === 1) _shRenderFiles();
  if (step === 3) { _shRenderExport(); _shEl("shStatus").textContent = ""; _shEl("shDone").hidden = true; }
  _shSyncBar();
}

function _shSyncBar() {
  const count = _shCount(), next = _shEl("shNext"), step = _sh.step;
  _shEl("shBar").hidden = step === 1 && !count;
  _shEl("shBack").hidden = step === 1;
  _shEl("shBack").disabled = _sh.active;
  _shEl("shOptions").inert = _sh.active;
  next.textContent = step === 3 ? `▶ הרץ (${count})` : `המשך לייצוא (${count})`;
  next.disabled = _sh.active || !count || (step === 2 && _shPicked().some((m) => !_shValid(m)));
}

function shNext() {
  if (_sh.step === 3) shRun();
  else _shSetStep(3);
}

function shBack() {
  _shSetStep(_sh.step === 3 && _sh.file && _sh.moments.length ? 2 : 1);
}

{
  const video = _shEl("shVideo");
  video.addEventListener("timeupdate", () => { if (_sh.stopAt !== null && video.currentTime >= _sh.stopAt) { video.pause(); _sh.stopAt = null; } });
  video.addEventListener("error", () => { if (video.dataset.src && _sh.playing) uiToast("הדפדפן לא יודע לנגן את הקובץ הזה. הרינדור יעבוד כרגיל.", "warn"); });
  for (const chip of document.querySelectorAll("#shOptions .chip-btn")) {
    chip.addEventListener("click", () => chip.setAttribute("aria-pressed", String(chip.getAttribute("aria-pressed") !== "true")));
  }
}
