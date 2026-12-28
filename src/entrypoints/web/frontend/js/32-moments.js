// 32-moments.js - 28.12.2026 (2.5): מסך הבחירה של "הקלטה ארוכה לכמה שורטס" (הרגעים שנמצאו, עם נגן וציון, לפני הרינדור)
// והצעת פרקים לסרטון. נטען בלחיצה הראשונה - bundle "moments". השרת: routes/moments.py

const _MOMENTS_MIN = 1, _MOMENTS_MAX = 180;   // כמו parse_picks בשרת
let _momentsRun = 0;
let _momentsStopAt = null;

const _momentsList = () => document.getElementById("momentsList");

function _momentsCount() {
  const count = _momentsList().querySelectorAll(".moment-pick:checked").length;
  document.getElementById("momentsCount").textContent = count ? `נבחרו ${count} רגעים` : "לא נבחרו רגעים";
  document.getElementById("momentsSave").disabled = !count;
}

function _momentsPlay(row, file) {
  const video = document.getElementById("momentsVideo"), start = _veParseTimeText(row.querySelector(".moment-start").value), end = _veParseTimeText(row.querySelector(".moment-end").value);
  if (start === null || end === null) return;
  const src = `/api/video_editor/source_stream?folder=${encodeURIComponent(state.folder)}&file=${encodeURIComponent(file)}`;
  if (video.dataset.src !== src) { video.dataset.src = src; video.src = src; }
  video.hidden = false;
  _momentsStopAt = end;
  video.currentTime = start;
  video.play().catch(() => {});
  for (const other of _momentsList().querySelectorAll(".moment-row.playing")) other.classList.remove("playing");
  row.classList.add("playing");
}

function _momentsRow(file, [start, end, peak, score], picked, best, marked) {
  const row = document.createElement("div");
  row.className = "moment-row";
  row.dataset.peak = peak;
  row.dataset.score = score;
  const pick = Object.assign(document.createElement("input"), {type: "checkbox", className: "moment-pick", checked: picked, onchange: _momentsCount});
  pick.setAttribute("aria-label", `הרגע ב-${_veFormatTime(peak)}`);
  const time = (className, value, label) => {
    const el = Object.assign(document.createElement("input"), {type: "text", className, value: _veFormatTime(value), dir: "ltr"});
    el.setAttribute("aria-label", label);
    return el;
  };
  const play = Object.assign(document.createElement("button"), {type: "button", textContent: "▶", title: "נגן את הרגע", onclick: () => _momentsPlay(row, file)});
  const meter = Object.assign(document.createElement("meter"), {min: 0, max: Math.max(best, 1), value: score});
  meter.setAttribute("aria-label", "ציון");
  const label = Object.assign(document.createElement("span"), {className: "ve-field-msg", dir: "ltr", textContent: `+${Math.round(score)} dB`});
  if (marked) Object.assign(label, {className: "ve-field-msg moment-marked", dir: "auto", textContent: "📍 סימנת בהקלטה", title: label.textContent});
  row.append(pick, play, time("moment-start", start, "התחלה"), time("moment-end", end, "סיום"), meter, label);
  return row;
}

function _momentsFile(file, data, saved, count) {
  const box = document.createElement("section"), title = document.createElement("h4");
  box.className = "moment-file";
  box.dataset.file = file;
  title.textContent = file;
  title.dir = "ltr";
  title.dataset.noI18n = "";
  box.append(title);
  // רגע שכבר נבחר (ואולי תוקן) מחליף את מה שנמצא באותו מקום
  const found = data.moments.filter(m => !saved.some(s => s[0] < m[1] && m[0] < s[1]));
  const all = [...saved, ...found].sort((a, b) => a[0] - b[0]);
  const best = Math.max(0, ...all.map(m => m[3]));
  const marks = new Set(data.marked || []), isMarked = (m) => marks.has(m[0]), free = found.filter(m => !isMarked(m));
  const top = new Set([...found.filter(isMarked), ...free.sort((a, b) => b[3] - a[3]).slice(0, Math.max(0, count - marks.size))]);
  for (const moment of all) box.append(_momentsRow(file, moment, saved.length ? saved.includes(moment) : top.has(moment), best, isMarked(moment)));
  if (!all.length) box.append(Object.assign(document.createElement("div"), {className: "hint", textContent: data.error || (data.no_audio ? "אין שמע לניתוח" : "לא נמצאו רגעים שבולטים. אפשר להעלות את הרגישות.")}));
  return box;
}

async function showMoments() {
  const run = ++_momentsRun, status = document.getElementById("momentsStatus"), folder = state.folder;
  const saved = (state.lsPicks || {}).folder === folder ? state.lsPicks.files : {};
  _momentsList().replaceChildren();
  _momentsCount();
  document.getElementById("momentsModalBg").classList.add("show");
  try {
    const list = await (await fetch(`/api/long_shorts/files?folder=${encodeURIComponent(folder)}`)).json();
    if (list.error) throw new Error(list.error);
    if (!list.files.length) throw new Error("אין קובצי וידאו בתיקייה.");
    const count = parseInt(_veValue("lsCount"), 10) || 5;
    for (const [i, file] of list.files.entries()) {
      if (run !== _momentsRun) return;
      status.textContent = `מחפש רגעים: ${i + 1} מתוך ${list.files.length}`;
      const resp = await fetch(`/api/long_shorts/moments?folder=${encodeURIComponent(folder)}&file=${encodeURIComponent(file)}&length=${encodeURIComponent(_veValue("lsLength") || 30)}&threshold=${encodeURIComponent(_veValue("lsThreshold") || 18)}`);
      const data = await resp.json();
      if (run !== _momentsRun) return;
      _momentsList().append(_momentsFile(file, resp.ok ? data : {moments: [], error: data.error || "הפעולה נכשלה"}, saved[file] || [], count));
      _momentsCount();
    }
    status.textContent = "הציון הוא כמה השיא חזק מהממוצע של ההקלטה. נגן, תקן זמנים ובחר.";
  } catch (e) {
    if (run === _momentsRun) status.textContent = e.message;
  }
}

function closeMoments() {
  _momentsRun++;                                      // עוצר חיפוש שעוד רץ
  const video = document.getElementById("momentsVideo");
  video.pause();
  video.hidden = true;
  video.removeAttribute("src");
  delete video.dataset.src;
  video.load();
  document.getElementById("momentsModalBg").classList.remove("show");
}

function saveMoments() {
  const files = {};
  let count = 0, bad = null;
  for (const row of _momentsList().querySelectorAll(".moment-row")) {
    if (!row.querySelector(".moment-pick").checked) continue;
    const start = _veParseTimeText(row.querySelector(".moment-start").value), end = _veParseTimeText(row.querySelector(".moment-end").value);
    const ok = start !== null && end !== null && end - start >= _MOMENTS_MIN && end - start <= _MOMENTS_MAX;
    row.classList.toggle("invalid", !ok);
    if (!ok) { bad = bad || row; continue; }
    const peak = Math.min(end, Math.max(start, Number(row.dataset.peak))), file = row.closest(".moment-file").dataset.file;
    (files[file] = files[file] || []).push([start, end, peak, Number(row.dataset.score)]);
    count++;
  }
  if (bad) { bad.scrollIntoView({block: "nearest"}); uiToast("יש רגע עם זמן לא תקין (בין שנייה ל-3 דקות)", "warn"); return; }
  if (!count) return;
  state.lsPicks = {folder: state.folder, files};
  document.getElementById("lsPickedText").textContent = `✅ ירונדרו רק ${count} הרגעים שבחרת`;
  updateRunEnabled();
  closeMoments();
}

// --- פרקים: הצעה שנכנסת לשדה "פרקים" ונערכת שם ---

async function suggestVeChapters() {
  const button = document.getElementById("veChaptersSuggest"), field = document.getElementById("veChapters");
  const o = _collectRunOptions(), file = _veClipScopeFile || _veValue("vePreviewFile");
  if (!state.folder || !file) { uiToast("בחר קודם תיקייה וקובץ בתצוגה המקדימה", "warn"); return; }
  if (field.value.trim() && !await veConfirm("להחליף את הפרקים שכתובים עכשיו?")) return;
  button.disabled = true;
  try {
    const resp = await fetch("/api/video_editor/suggest_chapters", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({folder: state.folder, file, trim_start: o.trim_start, trim_duration: o.trim_duration, remove_ranges: _veParseRangesText(o.remove_ranges), speed: o.speed})});
    const data = await resp.json();
    if (!resp.ok) { uiToast(data.error || "הפעולה נכשלה", "warn"); return; }
    if (!data.chapters.length) { uiToast("לא נמצא לפי מה לחלק את הסרטון לפרקים (או שהוא קצר מדקה)", "warn"); return; }
    const say = (text) => uiTranslate(text) || text, stamp = (t) => _veFormatTime(Math.floor(t));
    const names = {start: () => say("פתיחה"), moment: () => say("רגע חזק"), part: (i) => say(`חלק ${i + 1}`)};
    _veSetFieldValue(field, data.chapters.map((c, i) => `${stamp(c.start)} ${names[c.kind](i)}`).join("\n"));
    uiToast(o.trim_silence || o.remove_mid_silence ? "נוספה הצעה. השקט נחתך רק ברינדור, אז הזמנים עלולים לזוז" : "נוספה הצעה לפרקים. כדאי לתת להם שמות", "ok");
  } finally { button.disabled = false; }
}

{
  const video = document.getElementById("momentsVideo");
  video.addEventListener("timeupdate", () => {
    if (_momentsStopAt !== null && video.currentTime >= _momentsStopAt) { video.pause(); _momentsStopAt = null; }
  });
  document.getElementById("momentsAll").addEventListener("click", () => {
    const picks = [..._momentsList().querySelectorAll(".moment-pick")], all = picks.every(pick => pick.checked);
    for (const pick of picks) pick.checked = !all;
    _momentsCount();
  });
  document.getElementById("momentsClose").addEventListener("click", closeMoments);
  document.getElementById("momentsSave").addEventListener("click", saveMoments);
  document.getElementById("momentsModalBg").addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); closeMoments(); } });
}
