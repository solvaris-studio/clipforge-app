// 29-home-screen.js - מסך הבית (2.5): מה לעשות, הפרויקטים האחרונים, מה רץ עכשיו ומה מחכה למשתמש. bundle "home" - נטען
// כשהמסך מוצג בפעם הראשונה (_uiRenderHome ב-65-ui-shell.js), יחד עם ה-HTML שלו (lazy-html:home) ועם הסיור המודרך.

function homeOpenShorts() {
  const script = (state.scripts || []).find((s) => s.id.endsWith("long_to_shorts.py"));
  switchTab("scripts");
  if (script) selectScript(script.id);
}

function _homeEl(tag, props, ...children) {
  const el = Object.assign(document.createElement(tag), props);
  el.append(...children);
  return el;
}

// --- להמשיך מאיפה שעצרת ---
async function homeLoadProjects() {
  const box = document.getElementById("homeProjects");
  let projects = [];
  try {
    projects = await fetch("/api/editor_projects").then((r) => r.json()).then((d) => d.projects || []);
  } catch (e) {
    box.replaceChildren(_uiEmpty("⚠️", "טעינת הפרויקטים נכשלה", "נסה לרענן את הדף."));
    return;
  }
  _uiPaletteProjects = projects;
  if (!projects.length) {
    box.replaceChildren(_uiEmpty("📁", "עוד אין פרויקטים", "בחר תיקייה בסטודיו - כל מה שתעשה בה נשמר אוטומטית כפרויקט."));
    return;
  }
  box.replaceChildren(...projects.slice(0, 3).map(_homeProject));
}

function _homeProject(project) {
  const thumb = _homeEl("span", {className: "home-thumb"});
  thumb.setAttribute("aria-hidden", "true");
  thumb.textContent = "🎞️";
  if (project.first_file && project.folder_exists) {
    const img = _homeEl("img", {alt: "", loading: "lazy", src: "/api/video_editor/file_thumbnail?size=card&path=" + encodeURIComponent(project.first_file)});
    img.onerror = () => img.remove();
    thumb.append(img);
  }
  const name = _homeEl("span", {className: "home-project-name", textContent: project.name || project.folder});
  const meta = _homeEl("span", {className: "home-project-meta", textContent: project.folder_exists ? uiRelativeTime(project.updated_at) : "התיקייה לא נמצאת"});
  const card = _homeEl("button", {type: "button", className: "home-project", title: project.folder, disabled: !project.folder_exists}, thumb, name, meta);
  card.onclick = () => openProject(project.folder);
  return card;
}

// --- רץ עכשיו: הריצה הפעילה עם פס, ומתחתיה הריצות האחרונות ---
function homeRenderNow() {
  const box = document.getElementById("homeNow");
  if (!_uiRun.active) {
    box.replaceChildren(..._uiLastHistoryRows.length ? [_homeEl("div", {className: "home-idle", textContent: "לא רץ כלום עכשיו. הריצות האחרונות:"})] : []);
    return;
  }
  let bar = box.querySelector("progress");
  if (!bar) {
    bar = _homeEl("progress", {max: 100});
    bar.setAttribute("aria-label", "התקדמות הריצה");
    const details = _homeEl("button", {type: "button", className: "btn-sm", textContent: "פרטים", onclick: uiGoToRunOwner});
    box.replaceChildren(_homeEl("div", {className: "home-now-row"}, _homeEl("span", {className: "home-now-label"}), _homeEl("span", {className: "home-now-pct"})), bar, details);
  }
  bar.value = _uiRun.pct;
  box.querySelector(".home-now-label").textContent = _uiRun.label || "▶ ריצה";
  box.querySelector(".home-now-pct").textContent = `${_uiRun.pct}%`;
}
document.addEventListener("cf-progress", homeRenderNow);
document.addEventListener("cf-finished", homeRenderNow);
document.addEventListener("cf-finished", homeLoadWaiting);

function homeRenderRuns() {
  homeRenderNow();
  const box = document.getElementById("homeRuns");
  if (!_uiLastHistoryRows.length) {
    box.replaceChildren(_uiRun.active ? "" : _uiEmpty("🕘", "עוד לא בוצעו ריצות", "ריצה ראשונה תופיע כאן עם סיכום התוצאה."));
    return;
  }
  box.replaceChildren(..._uiLastHistoryRows.slice(0, 3).map(_uiFeedItem));
}

// --- מחכה לך: רק מה שיש; כל מקור בנפרד, כך שתקלה באחד לא מסתירה את האחרים ---
const _homeJson = (url) => fetch(url).then((r) => (r.ok ? r.json() : null)).catch(() => null);

async function homeLoadWaiting() {
  const [approvals, packages, backup] = await Promise.all([_homeJson("/api/approvals"), _homeJson("/api/dataviz/packages"), _homeJson("/api/backup/daily")]);
  const clips = Array.isArray(approvals) ? approvals.length : 0;
  const charts = Array.isArray(packages) ? packages.filter((p) => p.status === "pending").length : 0;
  const rows = [];
  const add = (icon, title, text, label, run, warn) => rows.push(_homeEl("div", {className: "home-wait" + (warn ? " warn" : "")},
    _homeEl("span", {className: "home-wait-ico", textContent: icon}),
    _homeEl("span", {className: "home-wait-main"}, _homeEl("b", {textContent: title}), _homeEl("span", {textContent: text})),
    _homeEl("button", {type: "button", textContent: label, onclick: run})));
  if (clips) add("✅", clips === 1 ? "קליפ אחד לאישור" : `${clips} קליפים לאישור`, "צפה, ואשר או דחה לפני הרינדור", "לאישור", () => switchTab("approvals"));
  if (charts) add("📊", charts === 1 ? "סרטון נתונים אחד לפרסום" : `${charts} סרטוני נתונים לפרסום`, "החבילה מוכנה: סרטון, תמונה ותיאור", "לאישור", () => switchTab("approvals"));
  if (backup && backup.enabled && backup.last_error) add("⚠️", "הגיבוי האחרון נכשל", backup.last_error, "לגיבוי", openSettingsModal, true);
  else if (backup && backup.enabled && backup.same_drive && backup.last_ok) {
    add("🗄️", "הגיבוי נשמר על אותו כונן של הנתונים", "עדיף לבחור תיקייה בכונן אחר", "בחר תיקייה", openSettingsModal, true);
  }
  document.getElementById("homeWaitingList").replaceChildren(...rows);
  document.getElementById("homeWaiting").hidden = !rows.length;
}

function homeRender(reload) {
  homeRenderRuns();
  if (reload) return Promise.all([homeLoadProjects(), homeLoadWaiting()]);
  return Promise.resolve();
}

// --- סיור מודרך קצר (פעם אחת, או מ-Ctrl+K) ---
const UI_TOUR_STEPS = [
  {target: ".nav-rail", title: "כל המסכים במקום אחד", text: "הסרגל בצד מחולק לקבוצות: יצירה, ספרייה ואוטומציה. ההגדרות והטלפון בתחתית."},
  {target: ".topbar-search", title: "Ctrl+K מוצא הכל", text: "סקריפט, הגדרה בעורך, פרויקט, מסך או פעולה - מתחילים להקליד ו-Enter."},
  {target: ".home-actions", title: "מסך הבית", text: "בוחרים מה לעשות. מתחת: הפרויקטים האחרונים, מה רץ עכשיו ומה מחכה לך."},
  {target: ".nav-rail .rail-studio", title: "הסטודיו", text: "עורך-העל במסך מלא: נגן חי, ציר-זמן עם מסלולים, סביבות עבודה ומפרידים נגררים. Esc או ⛶ יוצאים."},
];
let _uiTourIndex = -1;

function _uiTourEls() {
  let spot = document.getElementById("tourSpot");
  let card = document.getElementById("tourCard");
  if (!spot) {
    spot = document.createElement("div"); spot.id = "tourSpot"; spot.className = "tour-spot";
    card = document.createElement("div"); card.id = "tourCard"; card.className = "tour-card";
    card.setAttribute("role", "dialog"); card.setAttribute("aria-modal", "true"); card.setAttribute("aria-labelledby", "tourTitle");
    document.body.append(spot, card);
  }
  return {spot, card};
}

function endUiTour() {
  _uiTourIndex = -1;
  document.getElementById("tourSpot")?.remove();
  document.getElementById("tourCard")?.remove();
  try { localStorage.setItem("uiTourSeen", "1"); } catch (e) { /* לא קריטי */ }
}

function _uiShowTourStep() {
  const step = UI_TOUR_STEPS[_uiTourIndex];
  if (!step) { endUiTour(); return; }
  const target = document.querySelector(step.target);
  if (!target || !target.offsetParent) { _uiTourIndex++; _uiShowTourStep(); return; }
  const {spot, card} = _uiTourEls();
  const rect = target.getBoundingClientRect();
  Object.assign(spot.style, {top: rect.top - 6 + "px", left: rect.left - 6 + "px", width: rect.width + 12 + "px", height: rect.height + 12 + "px"});
  card.innerHTML = "";
  const counter = document.createElement("div"); counter.className = "tour-step"; counter.textContent = `${_uiTourIndex + 1} / ${UI_TOUR_STEPS.length}`;
  const title = document.createElement("h3"); title.className = "tour-title"; title.id = "tourTitle"; title.textContent = step.title;
  const text = document.createElement("p"); text.className = "tour-text"; text.textContent = step.text;
  const actions = document.createElement("div"); actions.className = "tour-actions";
  const skip = document.createElement("button"); skip.type = "button"; skip.className = "btn-ghost"; skip.textContent = "דלג"; skip.onclick = endUiTour;
  const next = document.createElement("button"); next.type = "button"; next.className = "btn-primary";
  next.textContent = _uiTourIndex === UI_TOUR_STEPS.length - 1 ? "סיום" : "הבא";
  next.onclick = () => { _uiTourIndex++; _uiShowTourStep(); };
  actions.append(skip, next);
  card.append(counter, title, text, actions);
  // הכרטיס ליד היעד - מתחתיו אם יש מקום, אחרת מעליו; לא יוצא מהמסך
  const cardWidth = Math.min(window.innerWidth * 0.92, 340);
  const below = rect.bottom + 14 + 200 < window.innerHeight;
  const top = below ? rect.bottom + 14 : Math.max(12, rect.top - 214);
  const rtl = getComputedStyle(document.body).direction === "rtl";
  let left = rtl ? rect.right - cardWidth : rect.left;
  if (rect.width < 120) left = rtl ? rect.left - cardWidth - 16 : rect.right + 16;
  left = Math.max(12, Math.min(window.innerWidth - cardWidth - 12, left));
  Object.assign(card.style, {top: (rect.width < 120 ? Math.min(rect.top, window.innerHeight - 220) : top) + "px", left: left + "px"});
  next.focus();
}

document.addEventListener("keydown", (e) => {
  if (_uiTourIndex < 0) return;
  if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); endUiTour(); }
  else if (e.key === "ArrowLeft" || e.key === "Enter") { if (e.target.closest && e.target.closest(".tour-card button")) return; _uiTourIndex++; _uiShowTourStep(); }
}, true);

window.addEventListener("resize", () => { if (_uiTourIndex >= 0) _uiShowTourStep(); });
