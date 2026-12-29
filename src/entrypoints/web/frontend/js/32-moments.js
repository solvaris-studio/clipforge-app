// 32-moments.js - הצעת פרקים לסרטון (2.5): נכנסת לשדה "פרקים" ונערכת שם. נטען בלחיצה הראשונה - bundle "moments".
// השרת: routes/moments.py. בחירת הרגעים לשורטס: 32-shorts-screen.js.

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
