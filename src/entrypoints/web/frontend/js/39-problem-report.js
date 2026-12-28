// 39-problem-report.js - 28.12.2026 (2.5): דוח תקלה מתוך אבחון המערכת (utils/shared/problem_report.py). הטקסט מוצג כאן, ורק
// המשתמש מחליט אם לשמור ולצרף. נטען בלחיצה הראשונה (openProblemReport ב-20-app-shell.js) - bundle "report"

async function buildProblemReport() {
  const box = document.getElementById("problemReportBox");
  box.hidden = false;
  box.innerHTML = '<div class="hint">אוסף את הנתונים...</div>';
  try {
    const resp = await fetch("/api/problem_report", {method: "POST"});
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "יצירת הדוח נכשלה");
    const text = Object.assign(document.createElement("textarea"), {id: "problemReportText", value: data.text, rows: 12, className: "u-w-full", dir: "ltr", spellcheck: false});
    text.setAttribute("aria-label", "דוח תקלה");
    const save = Object.assign(document.createElement("button"), {type: "button", id: "problemReportSave", textContent: "⬇️ שמור קובץ"});
    save.addEventListener("click", () => {
      const url = URL.createObjectURL(new Blob([text.value], {type: "text/plain;charset=utf-8"}));
      Object.assign(document.createElement("a"), {href: url, download: data.filename}).click();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    });
    const issue = Object.assign(document.createElement("a"), {className: "btn-sm", target: "_blank", rel: "noopener", href: data.issue_url, textContent: "🐞 פתח דיווח ב-GitHub"});
    const row = Object.assign(document.createElement("div"), {className: "tc-row u-margin-top-6px"});
    row.append(save, issue);
    const hint = Object.assign(document.createElement("div"), {className: "hint u-block u-margin-top-8px",
      textContent: "הדוח נשאר במחשב הזה. סודות, נתיבים ושם המשתמש הוסרו, אבל כדאי לעבור עליו לפני שמצרפים: דיווח ב-GitHub גלוי לכולם. אפשר למחוק כאן שורות לפני השמירה."});
    box.replaceChildren(hint, text, row);
  } catch (e) {
    box.innerHTML = '<div class="hint bad">' + uiEscape(e.message) + "</div>";
  }
}
