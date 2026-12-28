// 28-first-run.js - ההפעלה הראשונה (2.5): שפה, תיקיית הסרטונים והיעדים, ואז ישר לסטודיו. bundle "first_run".
// נפתח לבד רק כשאין פרויקטים וההיכרות עוד לא הוצגה (_uiMaybeStartTour ב-68-ui-polish.js), ותמיד מ-Ctrl+K.

const _firstRun = {step: 0, folder: "", targets: ["youtube"]};
const _FIRST_RUN_STEPS = ["language", "folder", "targets"];

function _frEl(id) { return document.getElementById(id); }

function openFirstRun() {
  Object.assign(_firstRun, {step: 0, folder: "", targets: ["youtube"]});
  _frEl("firstRunBg").classList.add("show");
  _firstRunRender();
}

// סגירה באמצע היא "לא עכשיו": לא חוזר לבד בפעם הבאה
function closeFirstRun() {
  _frEl("firstRunBg").classList.remove("show");
  try { localStorage.setItem("uiTourSeen", "1"); } catch (e) { /* לא קריטי */ }
}

function firstRunMove(delta) {
  if (_firstRun.step + delta >= _FIRST_RUN_STEPS.length) { _firstRunFinish(); return; }
  _firstRun.step = Math.max(0, _firstRun.step + delta);
  _firstRunRender();
}

function _firstRunRender() {
  const step = _firstRun.step;
  _frEl("firstRunCount").textContent = `שלב ${step + 1} מתוך ${_FIRST_RUN_STEPS.length}`;
  _frEl("firstRunBar").value = step + 1;
  for (const section of _frEl("firstRunBg").querySelectorAll("[data-step]")) section.hidden = section.dataset.step !== _FIRST_RUN_STEPS[step];
  _frEl("firstRunBack").textContent = step ? "חזרה" : "לא עכשיו";
  _firstRunSyncNext();
  if (step === 0) _firstRunLanguages();
  else if (step === 1) _firstRunFolders();
  else _firstRunTargets();
}

function _firstRunSyncNext() {
  const last = _firstRun.step === _FIRST_RUN_STEPS.length - 1;
  _frEl("firstRunNext").textContent = last ? "פתח את הסטודיו" : "המשך";
  _frEl("firstRunNext").disabled = _firstRun.step === 1 && !_firstRun.folder;
}

function _firstRunChoice(title, text, pressed, onclick) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "first-run-choice";
  button.setAttribute("aria-pressed", String(pressed));
  const name = document.createElement("b");
  name.textContent = title;
  button.append(name);
  if (text) button.append(Object.assign(document.createElement("span"), {textContent: text}));
  button.onclick = onclick;
  return button;
}

function _firstRunLanguages() {
  _frEl("firstRunLanguages").replaceChildren(...UI_LANGUAGES.map(({code, name, dir}) => {
    const button = _firstRunChoice(name, "", code === _uiLang, async () => { await setUiLanguage(code); _firstRunLanguages(); });
    Object.assign(button, {lang: code, dir});
    button.dataset.noI18n = "";
    return button;
  }));
}

async function _firstRunFolders() {
  const box = _frEl("firstRunFolders");
  uiSkeleton(box, 3);
  let sources = [];
  try { sources = (await (await fetch("/api/recording/import/sources")).json()).sources || []; } catch (e) { /* נשארת הבחירה מהמחשב */ }
  const pick = (folder) => { _firstRun.folder = folder; draw(); _firstRunSyncNext(); };
  const draw = () => {
    const known = sources.filter((s) => s.path && s.new);
    const other = _firstRun.folder && !known.some((s) => s.path === _firstRun.folder);
    box.replaceChildren(
      ...known.map((s) => _firstRunChoice("📁 " + s.label, s.new === 1 ? "נמצא קליפ אחד" : `נמצאו ${s.new} קליפים`, s.path === _firstRun.folder, () => pick(s.path))),
      _firstRunChoice("📂 תיקייה אחרת", other ? _firstRun.folder : "בחירה מהמחשב", !!other, async () => {
        state.browseTarget = pick;
        state.browseMode = "folder";
        await browseTo(_firstRun.folder || "");
        _frEl("modalBg").classList.add("show");
      }));
  };
  draw();
}

async function _firstRunTargets() {
  const schema = await _veLoadSchema();
  const box = _frEl("firstRunTargets");
  const draw = () => box.replaceChildren(...VE_MAIN_TARGETS.filter((id) => (schema.targets || {})[id]).map((id) => {
    const target = schema.targets[id];
    return _firstRunChoice(`${target.icon} ${target.label}`, id === "youtube" ? "סרטון רחב" : "סרטון לאורך", _firstRun.targets.includes(id), () => {
      _firstRun.targets = _firstRun.targets.includes(id) ? _firstRun.targets.filter((x) => x !== id) : [..._firstRun.targets, id];
      draw();
    });
  }));
  draw();
}

function _firstRunFinish() {
  closeFirstRun();
  setVeMode("simple");
  openStudio();
  _frEl("folderInput").value = _firstRun.folder;
  onFolderTyped();
  _veSetTargets(_firstRun.targets);
}
