// 48-transcript-editor.js - עורך התמלול לפני שריפה (item 70, גל 7), שהורחב ב-28.12.2026 (2.5): נגן, הדגשה, פיצול וחיבור
// שורות, החלפה והזזת זמנים. נטען כשפותחים אותו (openVeTranscriptDialog) - bundle "transcript"

let _veTranscriptJob = null;

function _veTranscriptSourcePath() {
  const name = _veValue("veTranscriptFile");
  return name ? _veFolderPath(name) : "";
}

function _veSyncTranscriptFiles() {
  const source = document.getElementById("vePreviewFile");
  const target = document.getElementById("veTranscriptFile");
  if (!source || !target) return;
  const previous = target.value;
  target.innerHTML = source.innerHTML;
  if ([...target.options].some(o => o.value === previous)) target.value = previous;
}

const _vePopulatePreviewFilesBeforeWave7 = _vePopulatePreviewFiles;
_vePopulatePreviewFiles = async function () {
  await _vePopulatePreviewFilesBeforeWave7();
  _veSyncTranscriptFiles();
};

function showVeTranscript() {
  _veSyncTranscriptFiles();
  if (!_veEl("veTranscriptFile").options.length) _vePopulatePreviewFiles();
  _veEl("veTranscriptModalBg").classList.add("show");
}
function closeVeTranscriptDialog() { _veEl("veTranscriptVideo").pause(); _veEl("veTranscriptModalBg").classList.remove("show"); }
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !_veEl("veConfirmModalBg").classList.contains("show")) closeVeTranscriptDialog();
});

function _veTranscriptStatus(text) {
  document.getElementById("veTranscriptStatus").textContent = text;
}

function _veSecondsToSrtClock(value) {
  const total = Math.max(0, Number(value) || 0);
  const h = Math.floor(total / 3600), m = Math.floor(total % 3600 / 60), sec = total % 60;
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${sec.toFixed(2).padStart(5, "0")}`;
}

function _veTranscriptRowEl(seg) {
  const row = document.createElement("div");
  row.className = "ve-transcript-row";
  const input = (className, value, label) => {
    const el = Object.assign(document.createElement("input"), {className, value});
    el.setAttribute("aria-label", label);
    return el;
  };
  const button = (className, text, title, onclick) => Object.assign(document.createElement("button"), {type: "button", className, textContent: text, title, onclick});
  const start = input("ve-tr-start", _veSecondsToSrtClock(seg.start), "התחלה"), end = input("ve-tr-end", _veSecondsToSrtClock(seg.end), "סיום");
  const text = input("ve-tr-text", (seg.text || "").replace(/\n/g, " "), "טקסט");
  start.dir = end.dir = "ltr";
  row.append(
    button("ve-tr-play", "▶", "נגן את השורה", () => _vePlayTranscriptRow(row)), start, end, text,
    button("ve-tr-mark", "🖍️", "הדגש את המילה שהסמן עליה", () => _veMarkTranscriptWord(text)),
    button("ve-tr-split", "✂️", "פצל את השורה במקום שהסמן עומד בו", () => _veSplitTranscriptRow(row)),
    button("ve-tr-merge", "⤴", "חבר לשורה שלפניה", () => _veMergeTranscriptRow(row)),
    button("ve-tr-remove", "✕", "מחק שורה", () => row.remove()));
  return row;
}

// --- 28.12.2026 (2.5): נגן ליד השורות, הדגשה, פיצול, חיבור, החלפה והזזה ---
let _veTranscriptStopAt = null;
const _veTrTime = (row, which) => _veParseTimeText(row.querySelector(`.ve-tr-${which}`).value);
const _veTrRows = () => [...document.querySelectorAll("#veTranscriptRows .ve-transcript-row")];

function _veTranscriptVideo() {
  const video = document.getElementById("veTranscriptVideo"), name = _veValue("veTranscriptFile");
  const src = name ? `/api/video_editor/source_stream?folder=${encodeURIComponent(state.folder)}&file=${encodeURIComponent(name)}` : "";
  if (video.dataset.src !== src) { video.dataset.src = src; if (src) video.src = src; else video.removeAttribute("src"); }
  video.hidden = !src;
  return video;
}

function _vePlayTranscriptRow(row) {
  const video = _veTranscriptVideo(), start = _veTrTime(row, "start"), end = _veTrTime(row, "end");
  if (start === null || end === null) return;
  _veTranscriptStopAt = end;
  video.currentTime = start;
  video.play().catch(() => {});
}

// הסמן בתוך מילה (או סימון של כמה מילים) -> *מילה*; לחיצה נוספת על מילה מסומנת מבטלת
function _veMarkTranscriptWord(input) {
  const value = input.value, marks = [...value.matchAll(/\*(\S(?:[^*]*?\S)?)\*/g)];
  let from = input.selectionStart ?? 0, to = input.selectionEnd ?? from;
  const old = marks.find(m => from >= m.index && from <= m.index + m[0].length);
  if (old) input.value = value.slice(0, old.index) + old[1] + value.slice(old.index + old[0].length);
  else {
    while (from > 0 && !/\s/.test(value[from - 1])) from--;
    while (to < value.length && !/\s/.test(value[to])) to++;
    const words = value.slice(from, to).trim();
    if (!words) { uiToast("שים את הסמן על מילה ולחץ שוב", "warn"); return; }
    from = value.indexOf(words, from);
    input.value = `${value.slice(0, from)}*${words.replace(/\*/g, "")}*${value.slice(from + words.length)}`;
  }
  input.focus();
  input.setSelectionRange(from + 1, from + 1);
}

function _veSplitTranscriptRow(row) {
  const input = row.querySelector(".ve-tr-text"), at = input.selectionStart ?? 0, value = input.value;
  const first = value.slice(0, at).trim(), second = value.slice(at).trim(), start = _veTrTime(row, "start"), end = _veTrTime(row, "end");
  if (!first || !second || start === null || end === null) { uiToast("שים את הסמן בין שתי מילים ולחץ שוב", "warn"); return; }
  const video = document.getElementById("veTranscriptVideo");
  // הנגן עומד בתוך השורה? מפצלים שם. אחרת - לפי אורך הטקסט
  const cut = video.currentTime > start + 0.1 && video.currentTime < end - 0.1 ? video.currentTime : start + (end - start) * first.length / (first.length + second.length);
  row.replaceWith(_veTranscriptRowEl({start, end: cut, text: first}), _veTranscriptRowEl({start: cut, end, text: second}));
}

function _veMergeTranscriptRow(row) {
  const before = row.previousElementSibling;
  if (!before) { uiToast("זו השורה הראשונה", "warn"); return; }
  before.querySelector(".ve-tr-text").value = `${before.querySelector(".ve-tr-text").value} ${row.querySelector(".ve-tr-text").value}`.trim();
  before.querySelector(".ve-tr-end").value = row.querySelector(".ve-tr-end").value;
  row.remove();
}

function replaceVeTranscript() {
  const find = _veValue("veTranscriptFind"), put = _veValue("veTranscriptReplace");
  if (!find) return;
  let count = 0;
  for (const row of _veTrRows()) {
    const input = row.querySelector(".ve-tr-text"), pieces = input.value.split(find);
    count += pieces.length - 1;
    input.value = pieces.join(put);
  }
  _veTranscriptStatus(count ? `הוחלפו ${count} מופעים.` : "הטקסט לא נמצא.");
}

function shiftVeTranscript() {
  const by = parseFloat(_veValue("veTranscriptShift"));
  if (!by) return;
  for (const row of _veTrRows()) for (const which of ["start", "end"]) {
    const time = _veTrTime(row, which);
    if (time !== null) row.querySelector(`.ve-tr-${which}`).value = _veSecondsToSrtClock(time + by);
  }
  _veTranscriptStatus(`הזמנים זזו ב-${by} שניות.`);
}

async function suggestVeCaptionWords(button) {
  const segments = _veCollectTranscript();
  if (!segments.length) { _veTranscriptStatus("אין עדיין שורות. תמלל או טען תמלול קודם."); return; }
  button.disabled = true;
  try {
    const res = await fetch("/api/video_editor/caption_words", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({segments})});
    const data = await res.json();
    if (!res.ok) { _veTranscriptStatus("⚠️ " + (data.error || "הפעולה נכשלה")); return; }
    const field = _veEl("veCaptionKeywords"), have = field.value.split(",").map(w => w.trim()).filter(Boolean);
    _veSetFieldValue(field, [...new Set([...have, ...data.words])].join(", "));
    _veTranscriptStatus(data.words.length ? `נוספו להדגשה: ${data.words.join(", ")}` : "לא נמצאו מילים שכדאי להדגיש.");
  } finally { button.disabled = false; }
}

document.getElementById("veTranscriptVideo").addEventListener("timeupdate", (e) => {
  const t = e.target.currentTime;
  if (_veTranscriptStopAt !== null && t >= _veTranscriptStopAt) { e.target.pause(); _veTranscriptStopAt = null; }
  for (const row of _veTrRows()) row.classList.toggle("playing", t >= _veTrTime(row, "start") && t < _veTrTime(row, "end"));
});
document.getElementById("veTranscriptFile").addEventListener("change", () => {      // הטקסט שייך לקובץ הקודם
  document.getElementById("veTranscriptRows").replaceChildren();
  document.getElementById("veTranscriptEditor").hidden = true;
  _veTranscriptJob = null;
  _veTranscriptStatus("");
  _veTranscriptVideo();
});

function _veRenderTranscript(segments) {
  const box = document.getElementById("veTranscriptRows");
  box.innerHTML = "";
  for (const seg of segments) box.appendChild(_veTranscriptRowEl(seg));
  document.getElementById("veTranscriptEditor").hidden = false;
  _veTranscriptVideo();
}

function addVeTranscriptRow() {
  const rows = [...document.querySelectorAll("#veTranscriptRows .ve-transcript-row")];
  const last = rows.length ? _veParseTimeText(rows[rows.length - 1].querySelector(".ve-tr-end").value) || 0 : 0;
  const row = _veTranscriptRowEl({start: last, end: last + 2, text: ""});
  document.getElementById("veTranscriptRows").appendChild(row);
  document.getElementById("veTranscriptEditor").hidden = false;
  row.querySelector(".ve-tr-text").focus();
}

function _veCollectTranscript() {
  const segments = [];
  for (const row of document.querySelectorAll("#veTranscriptRows .ve-transcript-row")) {
    const text = row.querySelector(".ve-tr-text").value.trim();
    if (!text) continue;
    const start = _veParseTimeText(row.querySelector(".ve-tr-start").value);
    const end = _veParseTimeText(row.querySelector(".ve-tr-end").value);
    row.classList.toggle("ve-invalid", start === null || end === null || end <= start);
    segments.push({start, end, text});
  }
  return segments;
}

async function startVeTranscription() {
  const path = _veTranscriptSourcePath();
  if (!path) { _veTranscriptStatus("בחר קובץ קודם (טען תיקייה/תור)."); return; }
  _veTranscriptStatus("🎙️ מתמלל... (עשוי לקחת דקה-שתיים)");
  const res = await fetch("/api/video_editor/transcribe", {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({path, language: _veValue("veCaptionsLanguage"), model: _veValue("veCaptionsModel") || "small"})});
  const data = await res.json();
  if (!res.ok) { _veTranscriptStatus("⚠️ " + (data.error || "התמלול נכשל")); return; }
  _veTranscriptJob = data.job_id;
  _vePollTranscription(data.job_id);
}

async function _vePollTranscription(jobId) {
  if (jobId !== _veTranscriptJob) return;
  const data = await (await fetch("/api/video_editor/transcribe_status?job_id=" + encodeURIComponent(jobId))).json();
  if (data.status === "running") { setTimeout(() => _vePollTranscription(jobId), 1500); return; }
  _veTranscriptJob = null;
  if (data.status === "error") { _veTranscriptStatus("⚠️ התמלול נכשל: " + data.error); return; }
  _veRenderTranscript(data.segments || []);
  _veTranscriptStatus(`✅ ${(data.segments || []).length} שורות - ערוך ושמור.`);
}

async function loadVeEditedTranscript() {
  const path = _veTranscriptSourcePath();
  if (!path) { _veTranscriptStatus("בחר קובץ קודם."); return; }
  const res = await fetch("/api/video_editor/captions_edit?path=" + encodeURIComponent(path));
  const data = await res.json();
  if (!res.ok) { _veTranscriptStatus("⚠️ " + (data.error || "הטעינה נכשלה")); return; }
  if (!data.exists) { _veTranscriptStatus("אין עדיין תמלול ערוך לקובץ הזה."); return; }
  _veRenderTranscript(data.segments);
  _veTranscriptStatus(`📂 נטען תמלול ערוך (${data.segments.length} שורות).`);
}

async function saveVeEditedTranscript() {
  const path = _veTranscriptSourcePath();
  const segments = _veCollectTranscript();
  if (document.querySelector("#veTranscriptRows .ve-invalid")) { _veTranscriptStatus("⚠️ יש שורות עם זמן לא תקין (מסומנות באדום)."); return; }
  const res = await fetch("/api/video_editor/captions_edit", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({path, segments})});
  const data = await res.json();
  _veTranscriptStatus(res.ok ? `💾 נשמר (${data.count} שורות) - ייעשה בו שימוש בריצה הבאה.` : "⚠️ " + (data.error || "השמירה נכשלה"));
}

async function deleteVeEditedTranscript() {
  const path = _veTranscriptSourcePath();
  if (!path || !(await veConfirm("למחוק את התמלול הערוך של הקובץ הזה? בריצה הבאה Whisper יתמלל מחדש.", {danger: true, okLabel: "מחק"}))) return;
  const res = await fetch("/api/video_editor/captions_edit?path=" + encodeURIComponent(path), {method: "DELETE"});
  const data = await res.json();
  document.getElementById("veTranscriptRows").innerHTML = "";
  document.getElementById("veTranscriptEditor").hidden = true;
  _veTranscriptStatus(data.deleted ? "🗑️ התמלול הערוך נמחק." : "לא היה תמלול ערוך.");
}
