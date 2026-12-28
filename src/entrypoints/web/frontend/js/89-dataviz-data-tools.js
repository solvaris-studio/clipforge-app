// 89-dataviz-data-tools.js - כלים למסך הנתונים של סרטוני הנתונים (28.12.2026, 2.5): סינון שורות לפי קטגוריה, מה השתנה
// בנתונים, וטיוטת קריינות. נקראים מ-84-dataviz-data.js ומ-82-dataviz-story.js; כאן, ב-bundle הרביעי (dataviz_plus), כדי של-dataviz_pro יישאר מקום.

// 28.12.2026 (2.5): סינון שורות לפי קטגוריה - משאירים רק חלק מהערכים של עמודה. נשמר ב-override, הקובץ לא משתנה
function _dvzFilterButton(src, card) {
  const active = src.categories.filter(c => c.active).length;
  const button = _dvzEdEl("button", "btn-sm dvz-filter-source", active ? `🔎 סינון (${active})` : "🔎 סינון");
  button.type = "button";
  button.title = "להשאיר רק חלק מהשורות, לפי עמודה עם קטגוריות";
  button.onclick = () => {
    const open = card.querySelector(".dvz-filter-edit");
    if (open) { open.remove(); return; }
    const box = _dvzEdEl("div", "dvz-filter-edit dvz-mapping-edit");
    const pick = _dvzEdEl("select");
    pick.setAttribute("aria-label", "עמודה לסינון");
    for (const c of src.categories) pick.appendChild(new Option(c.column + (c.active ? " ✓" : ""), c.column));
    pick.value = (src.categories.find(c => c.active) || src.categories.find(c => c.column !== src.entity) || src.categories[0]).column;
    const list = _dvzEdEl("div", "dvz-filter-values");
    const all = _dvzEdEl("button", "btn-xs", "סמן הכול");
    const none = _dvzEdEl("button", "btn-xs", "נקה הכול");
    const save = _dvzEdEl("button", "btn-sm btn-primary", "💾 שמור סינון");
    for (const b of [all, none, save]) b.type = "button";
    const boxes = () => [...list.querySelectorAll("input")];
    const sync = () => { save.disabled = !boxes().some(b => b.checked); };
    const draw = () => {
      list.replaceChildren(...src.categories.find(c => c.column === pick.value).values.map(v => {
        const label = _dvzEdEl("label", "dvz-filter-value");
        const check = _dvzEdEl("input");
        check.type = "checkbox";
        check.value = v.value;
        check.checked = v.on;
        check.onchange = sync;
        label.append(check, ` ${v.value} (${v.rows})`);
        return label;
      }));
      sync();
    };
    pick.onchange = draw;
    all.onclick = () => { boxes().forEach(b => { b.checked = true; }); sync(); };
    none.onclick = () => { boxes().forEach(b => { b.checked = false; }); sync(); };
    save.onclick = () => _dvzDataAction(async () => {
      const resp = await fetch("/api/dataviz/episodes/source_filter", {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({episode: dvzState.selected, source: src.index, column: pick.value, values: boxes().filter(b => b.checked).map(b => b.value)})});
      const data = await _dvzJson(resp);
      if (!resp.ok) throw new Error(data.error || "השמירה נכשלה");
      await _dvzDataChanged();
    }, "✅ הסינון נשמר - קובץ הנתונים לא השתנה.");
    draw();
    box.append(pick, all, none, list, save);
    card.querySelector(".dvz-source-head").after(box);
  };
  return button;
}

// 28.12.2026 (2.5): מה בדיוק השתנה בנתונים - כמה נקודות נוספו, נמחקו ועודכנו, והשינויים הגדולים לפי תאריך
function _dvzChangesView(changes) {
  const box = _dvzEdEl("div", "dvz-data-changes");
  if (!changes) return box;
  if (!changes.added && !changes.removed && !changes.changed) {
    box.append(_dvzEdEl("p", "hint", "אין הבדל בנתונים."));
    return box;
  }
  const chips = _dvzEdEl("p", "");
  for (const [count, label] of [[changes.added, "➕ נוספו"], [changes.removed, "➖ נמחקו"], [changes.changed, "✏️ השתנו"], [changes.same, "ללא שינוי"]]) {
    if (count) chips.append(_dvzEdEl("span", "dvz-chip", `${label}: ${count}`), " ");
  }
  box.append(chips);
  const range = (r) => r.length ? `${r[0]} – ${r[1]}` : "—";
  if (range(changes.before) !== range(changes.after)) box.append(_dvzEdEl("p", "hint", `טווח התאריכים: ${range(changes.before)} ← ${range(changes.after)}`));
  const fmt = (v) => v === null ? "—" : v.toLocaleString("he-IL", {maximumFractionDigits: 2});
  const kinds = {added: "נוסף", removed: "נמחק", changed: "השתנה"};
  const details = _dvzEdEl("details", "");
  const total = changes.added + changes.removed + changes.changed;
  const scroll = _dvzEdEl("div", "dvz-table-scroll");
  scroll.append(_dvzTable(["תאריך", "ישות", "מה קרה", "לפני", "אחרי"],
    changes.rows.map(r => [r.date, r.entity, kinds[r.kind], fmt(r.before), fmt(r.after)]), "dvz-changes-rows"));
  details.append(_dvzEdEl("summary", "", changes.rows.length < total ? `השינויים הגדולים (${changes.rows.length} מתוך ${total})` : `כל השינויים (${total})`), scroll);
  box.append(details);
  return box;
}

// --- 20.10.2026: טיוטת תסריט קריינות מהנתונים - הרגעים החזקים ומשפט לכל אחד (Gemini לפי כללי המכסה; בלעדיו - טיוטה מקומית) ---
function _dvzScriptDraftButton(items, commit) {
  const tools = _dvzEdEl("span", "dvz-script-draft");
  const scope = _dvzEdEl("select");   // 28.12.2026 (2.5): על מה לכתוב, ומי מנסח - כברירת מחדל תבנית מקומית
  scope.id = "dvzScriptDraftScope";
  scope.setAttribute("aria-label", "על מה לכתוב משפט");
  for (const [value, label] of [["moments", "רגעים בולטים"], ["events", "כל אירוע"], ["all", "אירועים ורגעים בולטים"]]) scope.appendChild(new Option(label, value));
  scope.value = (_dvzEvents() || []).length ? "all" : "moments";
  const ai = _dvzEdEl("input");
  ai.type = "checkbox";
  ai.id = "dvzScriptDraftAi";
  const aiLabel = _dvzEdEl("label", "");
  aiLabel.title = "שם הסרטון, האירועים והמספרים של הרגעים נשלחים ל-Google. צריך מפתח Gemini";
  aiLabel.append(ai, " ניסוח עם Gemini");
  const button = _dvzEdEl("button", "btn-sm", "✨ טיוטה מהנתונים");
  button.type = "button";
  button.id = "dvzScriptDraftBtn";
  button.title = "שיאים, החלפות מקום ראשון, הימים עם התוספת הגדולה והסוף - משפט לכל אחד, לעריכה";
  button.onclick = async () => {
    if (items.length && !await veConfirm("להחליף את התסריט הנוכחי בטיוטה חדשה?", {okLabel: "✨ החלף"})) return;
    const status = document.getElementById("dvzEditorStatus");
    status.textContent = "⏳";
    try {
      const resp = await fetch("/api/dataviz/narration_draft", {method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({episode: dvzState.selected, draft: dvzEd.draft, scope: scope.value, gemini: ai.checked})});
      const data = await _dvzJson(resp);
      if (!resp.ok) throw new Error(data.error || "הטיוטה נכשלה");
      if (!data.lines.length) { status.textContent = data.warning; return; }
      items.splice(0, items.length, ...data.lines.map(line => ({date: line.date, text: line.text})));
      commit();
      _dvzRenderEditor();
      status.textContent = (data.source === "gemini" ? "✨ טיוטה מ-Gemini" : "📝 טיוטה מקומית") + (data.warning ? " - " + data.warning : "") + " - עורכים ושומרים.";
    } catch (e) {
      status.textContent = "שגיאה: " + e.message;
    }
  };
  tools.append(scope, aiLabel, button);
  return tools;
}
