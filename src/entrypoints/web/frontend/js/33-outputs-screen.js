// 33-outputs-screen.js - מסך "תוצרים" (23.10.2026): כל הסרטונים שהכלים ייצרו (GET /api/outputs, utils/shared/outputs_index.py),
// עם סינון לפי שם, כלי ותאריך, ולצידם חלונית של הסרטון שנבחר. נטען רק כשפותחים את המסך (frontend_assembly.LAZY_JS["outputs"], וה-HTML ב-lazy-html:outputs).
// הפעולות דרך routes קיימים: ניגון ותמונה ממוזערת של הסטודיו, /api/open_folder, /api/outputs/studio ואז openProject,
// וטופס הפרסום (28.12.2026): כותרת, תיאור, תגיות ותמונה פעם אחת, ושורה עם מונה וכפתור לכל פלטפורמה (routes/publish.py).
const OUTPUT_TOOL_LABELS = {studio: "🎬 סטודיו", timelapses: "⏱️ טיימלאפס", highlight_reels: "✨ היילייטס", dataviz: "📊 סרטוני נתונים", long_to_shorts: "✂️ Shorts", rocket_shorts: "🚀 פרסום Shorts"};
const OUTPUTS_SHOWN = 120;
let _outputs = [];
let _selectedOutput = null;
let _outputTool = "";
const _outputDurations = new Map();   // נתיב -> שניות. נשאר עד שסוגרים את הדף, כדי שסינון לא יבקש שוב

async function loadOutputs() {
  const list = document.getElementById("outputsList");
  uiSkeleton(list, 3);
  try {
    const res = await fetch("/api/outputs");
    if (!res.ok) throw new Error("טעינת התוצרים נכשלה");
    const data = await res.json();
    _outputs = data.outputs;
    _renderOutputTools(data.tools.filter((tool) => _outputs.some((item) => item.tool === tool)));
  } catch (e) {
    _outputs = [];
    list.innerHTML = `<div class="empty-msg">${uiEscape(e.message)}</div>`;
    return;
  }
  renderOutputs();
}

const _outputToolName = (tool) => (OUTPUT_TOOL_LABELS[tool] || tool).replace(/^[^\p{L}]+/u, "");

// כפתור לכל כלי שיש ממנו סרטונים. כלי שנבחר ונעלם (הסרטון האחרון נמחק) - חוזרים ל"הכל"
function _renderOutputTools(tools) {
  if (!tools.includes(_outputTool)) _outputTool = "";
  document.getElementById("outputsFilterTool").replaceChildren(...["", ...tools].map((tool) => {
    const chip = Object.assign(document.createElement("button"), {type: "button", className: "chip-btn", textContent: tool ? _outputToolName(tool) : "הכל"});
    chip.dataset.tool = tool;
    chip.setAttribute("aria-pressed", String(tool === _outputTool));
    chip.onclick = () => {
      _outputTool = tool;
      for (const other of chip.parentElement.children) other.setAttribute("aria-pressed", String(other === chip));
      renderOutputs();
    };
    return chip;
  }));
}

function _outputsMatching() {
  const text = document.getElementById("outputsFilterName").value.trim().toLowerCase();
  const days = Number(document.getElementById("outputsFilterDate").value);
  const since = new Date();
  since.setHours(0, 0, 0, 0);
  if (days > 1) since.setDate(since.getDate() - (days - 1));
  return _outputs.filter((item) => (!text || item.name.toLowerCase().includes(text)) && (!_outputTool || item.tool === _outputTool)
    && (!days || item.mtime * 1000 >= since.getTime()));
}

function renderOutputs() {
  const list = document.getElementById("outputsList");
  const matching = _outputsMatching();
  const summary = document.getElementById("outputsSummary");
  summary.textContent = !_outputs.length ? "" : `${matching.length} סרטונים`
    + (matching.length > OUTPUTS_SHOWN ? " · מוצגים רק החדשים ביותר - אפשר לצמצם בסינון" : "");
  list.innerHTML = "";
  if (!matching.length) {
    const empty = document.createElement("div");
    empty.className = "empty-msg";
    empty.textContent = _outputs.length ? "אין תוצרים שמתאימים לסינון." : "אין עדיין תוצרים. סרטון שהסטודיו או כלי אחר ייצרו יופיע כאן.";
    list.appendChild(empty);
    return;
  }
  const grid = document.createElement("div");
  grid.className = "gallery-grid";
  for (const item of matching.slice(0, OUTPUTS_SHOWN)) {
    const card = document.createElement("button");
    card.type = "button";
    card.className = "gallery-card output-card";
    card.classList.toggle("selected", _selectedOutput?.path === item.path);
    card.dataset.path = item.path;
    const picture = Object.assign(document.createElement("span"), {className: "output-picture"});
    const img = document.createElement("img");
    img.loading = "lazy";
    img.src = "/api/video_editor/output_thumbnail?path=" + encodeURIComponent(item.path);
    img.alt = "";
    img.onerror = () => { img.style.display = "none"; };
    const name = document.createElement("div");
    name.className = "gallery-card-name";
    name.textContent = item.name;
    name.title = item.path;
    const meta = document.createElement("div");
    meta.className = "gallery-card-name hint";
    meta.textContent = [_outputToolName(item.tool), uiRelativeTime(new Date(item.mtime * 1000))].join(" · ");
    meta.title = _formatFileSize(item.size);
    picture.append(img, Object.assign(document.createElement("span"), {className: "output-time", dir: "ltr"}));
    card.append(picture, name, meta);
    card.onclick = () => selectOutput(item, card);
    grid.appendChild(card);
  }
  list.appendChild(grid);
  _showOutputDurations();
}

// האורך מגיע אחרי הרשימה ובנתחים: ffprobe על מאות קבצים לא מעכב את פתיחת המסך, והחדשים מקבלים אותו ראשונים
let _outputDurationsRun = 0;
async function _showOutputDurations() {
  const run = ++_outputDurationsRun, cards = [...document.querySelectorAll("#outputsList .output-card")];
  const show = () => {
    for (const card of cards) card.querySelector(".output-time").textContent = uiFormatDuration(_outputDurations.get(card.dataset.path));
  };
  show();
  const missing = cards.map((card) => card.dataset.path).filter((path) => !_outputDurations.has(path));
  while (missing.length) {
    const paths = missing.splice(0, 20);
    const data = await fetch("/api/outputs/durations", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({paths})})
      .then((resp) => (resp.ok ? resp.json() : null)).catch(() => null);
    if (!data) return;                                  // בלי אורך הכרטיס עדיין שימושי; הטעינה הבאה תנסה שוב
    for (const path of paths) _outputDurations.set(path, data.durations[path] ?? null);
    if (run !== _outputDurationsRun) return;            // הרשימה התחלפה (סינון), והיא מבקשת את השאר בעצמה
    show();
  }
}

function closeOutput() {
  const path = _selectedOutput?.path, preview = document.getElementById("outputsPreview");
  _selectedOutput = null;
  preview.pause();
  preview.removeAttribute("src");
  preview.load();
  preview.hidden = true;
  document.getElementById("outputsDetails").hidden = true;
  for (const btn of document.querySelectorAll(".output-action")) btn.disabled = true;
  for (const card of document.querySelectorAll(".output-card.selected")) card.classList.remove("selected");
  [...document.querySelectorAll(".output-card")].find((card) => card.dataset.path === path)?.focus();
}

function selectOutput(item, card) {
  _selectedOutput = item;
  document.getElementById("outputsDetails").hidden = false;
  document.getElementById("outputsName").textContent = item.name;
  document.getElementById("outputsStatus").textContent = "";
  for (const btn of document.querySelectorAll(".output-action")) btn.disabled = false;
  const preview = document.getElementById("outputsPreview");
  preview.src = "/api/video_editor/stream?path=" + encodeURIComponent(item.path);
  preview.hidden = false;
  for (const el of document.querySelectorAll(".output-card.selected")) el.classList.remove("selected");
  card?.classList.add("selected");
  _loadPublishForm();
}

async function _postOutput(url, extra = {}) {
  const resp = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({path: _selectedOutput.path, ...extra})});
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(data.error || "הפעולה נכשלה");
  return data;
}

async function openOutputFolder() {
  if (!_selectedOutput) return;
  try {
    await _postOutput("/api/open_folder");
  } catch (e) {
    uiToast(e.message, "warn");
  }
}

async function openOutputInStudio() {
  if (!_selectedOutput) return;
  try {
    const data = await _postOutput("/api/outputs/studio");
    openProject(data.folder);
  } catch (e) {
    uiToast(e.message, "warn");
  }
}

// --- טופס הפרסום. הטקסט נשמר לכל סרטון עד שסוגרים את הדף, כדי שמעבר לסרטון אחר וחזרה לא ימחק אותו ---
const _publishDrafts = new Map();
let _publishTimer = 0;
let _publishRequest = 0;

function _publishDraft() {
  if (!_publishDrafts.has(_selectedOutput.path)) _publishDrafts.set(_selectedOutput.path, {title: "", description: "", tags: "", thumbnail_at: null});
  return _publishDrafts.get(_selectedOutput.path);
}

function _loadPublishForm() {
  const draft = _publishDraft();
  document.getElementById("publishTitle").value = draft.title;
  document.getElementById("publishDescription").value = draft.description;
  document.getElementById("publishTags").value = draft.tags;
  _showPublishThumbnail();
  _checkPublishForm();
}

function publishFormChanged() {
  if (!_selectedOutput) return;
  Object.assign(_publishDraft(), {title: document.getElementById("publishTitle").value,
    description: document.getElementById("publishDescription").value, tags: document.getElementById("publishTags").value});
  clearTimeout(_publishTimer);
  _publishTimer = setTimeout(_checkPublishForm, 300);
}

async function _checkPublishForm() {
  if (!_selectedOutput) return;                         // החלונית נסגרה בזמן ההמתנה
  const request = ++_publishRequest;   // תשובה ישנה שמגיעה אחרי חדשה לא מציגה מונה לא נכון
  try {
    const data = await _postOutput("/api/publish/check", _publishDraft());
    if (request === _publishRequest) _renderPublishPlatforms(data.platforms);
  } catch (e) {
    if (request === _publishRequest) document.getElementById("publishPlatforms").replaceChildren(Object.assign(document.createElement("div"), {className: "empty-msg", textContent: e.message}));
  }
}

document.getElementById("outputsDetails").addEventListener("keydown", (e) => { if (e.key === "Escape") closeOutput(); });

const PUBLISH_BUTTONS = {api: "📺 העלה", package: "📦 הכן חבילה", bot: "💬 שלח"};

// השורות נבנות פעם אחת ומתעדכנות במקום - הקלדה לא מזיזה את הפוקוס מכפתור
function _renderPublishPlatforms(rows) {
  const box = document.getElementById("publishPlatforms");
  if ([...box.children].map((el) => el.dataset.platform).join() !== rows.map((row) => row.id).join()) {
    box.replaceChildren(...rows.map((row) => {
      const el = Object.assign(document.createElement("div"), {className: "tc-row publish-row"});
      el.dataset.platform = row.id;
      const name = document.createElement("strong");
      name.append(Object.assign(document.createElement("bdi"), {textContent: row.label}));   // בעברית: מיושר לימין, והסוגריים במקומם
      const button = Object.assign(document.createElement("button"), {type: "button", textContent: PUBLISH_BUTTONS[row.how]});
      button.setAttribute("aria-label", button.textContent + ": " + row.label);
      button.onclick = () => publishOutput(row);
      el.append(name, Object.assign(document.createElement("span"), {className: "hint u-grow"}), button);
      return el;
    }));
  }
  rows.forEach((row, i) => {
    const count = (used, limit) => `${used.toLocaleString("en")}/${limit.toLocaleString("en")}`;
    const over = row.used > row.limit || row.title_used > row.title_limit;
    const parts = [row.title_limit ? `כותרת ${count(row.title_used, row.title_limit)}` : "",
      row.bytes ? `תיאור ${count(row.used, row.limit)} בתים` : `טקסט ${count(row.used, row.limit)}`, over ? "⚠️ ארוך מדי, יקוצר" : ""];
    const info = box.children[i].children[1];
    info.replaceChildren(...[...parts.filter(Boolean), ...row.warnings.map((text) => "⚠️ " + text)]
      .map((text) => Object.assign(document.createElement("span"), {textContent: text})));
    info.classList.toggle("over", over);
  });
}

async function suggestPublishText() {
  const path = _selectedOutput.path, button = document.getElementById("publishSuggestBtn");
  button.disabled = true;
  try {
    const data = await _postOutput("/api/publish/suggest");
    Object.assign(_publishDrafts.get(path), {title: data.title, description: data.description, tags: data.tags.join(", ")});
    if (_selectedOutput?.path === path) _loadPublishForm();
    uiToast(data.source === "ai" ? "🤖 הטקסט מ-Gemini. כדאי לקרוא לפני שמפרסמים" : "📝 הטקסט מתבנית לפי המשחק", "ok");
  } catch (e) {
    uiToast(e.message, "warn");
  } finally {
    button.disabled = false;
  }
}

function pickPublishThumbnail() {
  const video = document.getElementById("outputsPreview");
  if (video.readyState < 2) return uiToast("הסרטון עוד לא נטען", "warn");
  video.pause();
  const scale = 96 / Math.max(video.videoWidth, video.videoHeight), canvas = document.createElement("canvas");
  canvas.width = Math.round(video.videoWidth * scale);
  canvas.height = Math.round(video.videoHeight * scale);
  canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
  Object.assign(_publishDraft(), {thumbnail_at: Number(video.currentTime.toFixed(3))});
  Object.defineProperty(_publishDraft(), "image", {value: canvas, configurable: true});   // לא נשלח לשרת (לא enumerable)
  _showPublishThumbnail();
}

function clearPublishThumbnail() {
  _publishDraft().thumbnail_at = null;
  _showPublishThumbnail();
}

function _showPublishThumbnail() {
  const {thumbnail_at: at, image} = _publishDraft(), canvas = document.getElementById("publishThumb");
  canvas.hidden = document.getElementById("publishFrameClear").hidden = at === null;
  if (at === null) return;
  canvas.width = image.width;
  canvas.height = image.height;
  canvas.getContext("2d").drawImage(image, 0, 0);
}

function publishOutput(row) {
  if (row.how === "api") return uploadOutputToYoutube();
  return row.how === "bot" ? sendOutputToDiscord() : buildOutputPackage(row.id);
}

// יוטיוב - העלאה פרטית כשמוגדר client_secret.json, אחרת עמוד ההעלאה הידני. תזמון: שדה datetime-local (הזמן של המכשיר
// הזה, נשלח כ-UTC); פרקים, Shorts וכתוביות - בשרת
async function uploadOutputToYoutube() {
  const status = document.getElementById("outputsStatus");
  try {
    const at = document.getElementById("outputsYoutubeAt").value;
    const data = await _postOutput("/api/clips/youtube_export", {..._publishDraft(), publish_at: at ? new Date(at).toISOString() : ""});
    if (!data.configured) return void window.open(data.fallback_url, "_blank");
    status.textContent = at ? "⏳ מעלה ליוטיוב (מתוזמן)..." : "⏳ מעלה ליוטיוב (פרטי)...";
    _watchOutputUpload(status);
  } catch (e) {
    uiToast(e.message, "warn");
  }
}

function _watchOutputUpload(status) {
  const timer = setInterval(async () => {
    const data = await fetch("/api/clips/youtube_status").then((r) => r.json()).catch(() => null);
    if (!data) return;
    if (data.in_progress) {
      status.textContent = `⏳ מעלה... ${data.percent}%`;
      return;
    }
    clearInterval(timer);
    status.textContent = data.success ? `✅ הועלה ל-YouTube! ID: ${data.video_id}` : `❌ העלאה נכשלה: ${data.error}`;   // כמו בגלריה
    if (data.success && data.warning) uiToast("⚠️ " + data.warning, "warn");
  }, 1500);
}

// 16.11.2026 (2.0): חבילת העלאה ל-TikTok / Reels / Twitch / Kick (/api/publish/package, utils/bot/upload_package.py):
// תיקייה עם הסרטון, הכיתוב והתמונה הממוזערת; הכיתוב מועתק ללוח, ודף ההעלאה נפתח
async function buildOutputPackage(platform) {
  const status = document.getElementById("outputsStatus");
  try {
    const data = await _postOutput("/api/publish/package", {..._publishDraft(), platform});
    status.textContent = `📦 החבילה מוכנה: ${data.folder}`;
    for (const warning of data.warnings || []) uiToast(warning, "warn");
    if (data.caption) {
      await navigator.clipboard.writeText(data.caption).then(() => uiToast("📋 הכיתוב הועתק", "ok"), () => {});
    }
    if (data.upload_url) window.open(data.upload_url, "_blank");
  } catch (e) {
    uiToast(e.message, "warn");
  }
}

// 17.11.2026: מה קרה לשליחה באמת - נשלח, נכשל (והסיבה), או שהבוט לא רץ. קודם ההודעה הייתה "נשלח" בכל מקרה.
function _watchDiscordSend(id, tries) {
  setTimeout(async () => {
    const row = ((await fetch(`/api/publish/discord?id=${id}`).then((r) => r.json()).catch(() => null)) || {}).row;
    if (row && row.status === "sent") return uiToast("💬 נשלח לדיסקורד", "ok");
    if (row && row.status === "failed") return uiToast("💬 השליחה לדיסקורד נכשלה: " + (row.error || ""), "warn");
    const sending = row && row.status === "sending" && tries < 200;   // הבוט שולח עכשיו - קובץ גדול לוקח יותר מחצי דקה
    if (tries >= 7 && !sending) return uiToast("💬 הקליפ עדיין בתור. ודא שהבוט של ClipForge רץ", "warn");
    _watchDiscordSend(id, tries + 1);
  }, 5000);
}

// 16.11.2026 (2.0): "שלח לדיסקורד" - נכנס לתור, והבוט שולח (cogs/clip_share_cog.py)
async function sendOutputToDiscord() {
  try {
    const data = await _postOutput("/api/publish/discord", _publishDraft());
    uiToast(data.channel_set ? "💬 בתור לשליחה" : "💬 בתור. קבע ערוץ: /clip_channel בדיסקורד", data.channel_set ? "" : "warn");
    if (data.channel_set) _watchDiscordSend(data.id, 0);
  } catch (e) {
    uiToast(e.message, "warn");
  }
}

// מהגלריה ("טופס פרסום", 40-gallery-publishing.js): אותו טופס לקליפ שנבחר שם, גם כשהוא לא ברשימת התוצרים
function openPublishForm(path) {
  const card = [...document.querySelectorAll(".output-card")].find((el) => el.dataset.path === path);
  selectOutput({path, name: path.split(/[\\/]/).pop()}, card);
  document.getElementById("publishTitle").focus({preventScroll: true});
}
