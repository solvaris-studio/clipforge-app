// 38-daily-backup.js - 28.12.2026 (2.5): הגיבוי היומי והשחזור, בחלון ההגדרות (utils/shared/auto_backup.py).
// נטען כשפותחים את החלון (openSettingsModal) - bundle "backup"

async function _backupCall(path, body) {
  const resp = await fetch("/api/backup/daily" + path, body === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body),
  });
  const data = await resp.json();
  if (!resp.ok) throw new Error(data.error || "הפעולה נכשלה");
  return data;
}

async function loadDailyBackup() {
  try { _renderDailyBackup(await _backupCall("")); }
  catch (e) { document.getElementById("dailyBackup").innerHTML = '<div class="hint bad">' + uiEscape(e.message) + "</div>"; }
}

function _backupWhen(iso) { return new Date(iso).toLocaleString(_uiLang === "en" ? "en-GB" : "he-IL", {dateStyle: "short", timeStyle: "short"}); }

function _backupEl(tag, props, ...children) {
  const el = Object.assign(document.createElement(tag), props);
  el.append(...children);
  return el;
}

function _renderDailyBackup(data) {
  const box = document.getElementById("dailyBackup");
  const enabled = _backupEl("input", {type: "checkbox", id: "dailyBackupEnabled", checked: data.enabled});
  enabled.addEventListener("change", () => _backupAction(() => _backupCall("/settings", {enabled: enabled.checked, folder: data.folder})));

  const last = _backupEl("div", {className: "hint", id: "dailyBackupLast",
    textContent: data.last_ok ? "הגיבוי האחרון: " + _backupWhen(data.last_ok) : "עוד לא נוצר גיבוי."});
  const notes = [];
  if (data.last_error) notes.push(_backupEl("div", {className: "hint bad", id: "dailyBackupError", textContent: "⚠️ " + data.last_error}));
  if (data.skipped.length) notes.push(_backupEl("div", {className: "hint", textContent: "⚠️ קבצים פתוחים שלא נכנסו לגיבוי: " + data.skipped.length, title: data.skipped.join("\n")}));
  if (data.same_drive) notes.push(_backupEl("div", {className: "hint", id: "dailyBackupSameDrive",
    textContent: "⚠️ הגיבוי נשמר על אותו כונן של הנתונים. אם הכונן יתקלקל, גם הגיבוי ילך לאיבוד. עדיף לבחור תיקייה בכונן אחר."}));

  const pick = _backupEl("button", {type: "button", className: "btn-sm", textContent: "📂 בחר תיקייה"});
  pick.addEventListener("click", () => _pickBackupFolder(data));
  const folderRow = _backupEl("div", {className: "backup-row"},
    _backupEl("span", {className: "backup-name", id: "dailyBackupFolder", textContent: data.folder || "תיקיית ברירת המחדל (בתוך הנתונים)", title: data.folder}), pick);
  if (data.folder) {
    const reset = _backupEl("button", {type: "button", className: "btn-sm", textContent: "ברירת מחדל"});
    reset.addEventListener("click", () => _backupAction(() => _backupCall("/settings", {enabled: enabled.checked, folder: ""})));
    folderRow.append(reset);
  }

  const now = _backupEl("button", {type: "button", id: "dailyBackupNow", className: "u-w-full u-margin-top-6px", textContent: "🗄️ גבה עכשיו"});
  now.addEventListener("click", () => _backupAction(() => _backupCall("/run", {}), "הגיבוי נוצר ונבדק"));

  const list = _backupEl("div", {id: "dailyBackupList", className: "u-margin-top-10px"}, ...data.backups.map(b => {
    const restore = _backupEl("button", {type: "button", textContent: "♻️ שחזר"});
    restore.addEventListener("click", () => _restoreDailyBackup(b));
    return _backupEl("div", {className: "backup-row"},
      _backupEl("span", {className: "backup-name", textContent: _backupWhen(b.modified_at * 1000) + (b.before_restore ? " · לפני שחזור" : "")}),
      _backupEl("span", {className: "hint backup-size", textContent: _formatBackupSize(b.size_bytes)}), restore);
  }));
  box.replaceChildren(
    _backupEl("label", {}, enabled, " גיבוי אוטומטי פעם ביום (הגדרות, פרויקטים, סגנונות והיסטוריה)"),
    last, ...notes, folderRow, now, list);
}

async function _backupAction(action, done) {
  const now = document.getElementById("dailyBackupNow");
  if (now) now.disabled = true;
  try {
    _renderDailyBackup(await action());
    if (done) uiToast(done, "ok");
  } catch (e) {
    uiToast(e.message, "warn");
    await loadDailyBackup();
  }
}

async function _pickBackupFolder(data) {
  state.browseTarget = (path) => _backupAction(() => _backupCall("/settings", {enabled: data.enabled, folder: path}));
  state.browseMode = "folder";
  await browseTo(data.folder || "");
  document.getElementById("modalBg").classList.add("show");
}

async function _restoreDailyBackup(backup) {
  const when = _backupWhen(backup.modified_at * 1000);
  if (!(await veConfirm(`לשחזר את הגיבוי מ-${when}?\n\nההגדרות, הפרויקטים וההיסטוריה יחזרו למצב שהיו בו אז. המצב הנוכחי נשמר קודם, ואפשר לחזור אליו מהרשימה.`, {danger: true, okLabel: "שחזר"}))) return;
  try {
    await _backupCall("/restore", {id: backup.id});
    await veConfirm("הגיבוי שוחזר. סגור את ClipForge ופתח אותו שוב, כדי שכל המסכים ייטענו מהנתונים ששוחזרו.", {okLabel: "הבנתי"});
  } catch (e) {
    alert("השחזור נכשל: " + e.message);
  }
  await loadDailyBackup();
}
