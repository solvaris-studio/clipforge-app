# utils/media/captions.py
#
# מתמלל את פס הקול עם faster-whisper ושורף כתוביות לתוך הווידאו (ffmpeg + libass),
# כי רוב הצפייה ב-Shorts/TikTok היא בלי קול. משנה את הקובץ במקום (render לקובץ
# זמני ואז החלפה אטומית), כך שהקורא לא צריך לטפל בנתיב חדש.

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata

WHISPER_MODEL_SIZE = "small"
# item 71/72 (102-ההצעות, גל 7): סגנונות כתוביות - classic (הקיים), bold (סגנון
# טיקטוק: מודגש עם קו-מתאר עבה), outline (קו-מתאר בלבד בלי צל), box (רקע כהה
# חצי-שקוף מאחורי הטקסט), karaoke (מילה-מילה, לפי חותמות-זמן של כל מילה).
# 28.12.2026 (2.5): active - השורה כולה מוצגת והמילה שנאמרת צבועה; words - קבוצות של עד 3 מילים שקופצות אחת אחרי השנייה.
CAPTION_STYLES = ("classic", "bold", "outline", "box", "karaoke", "active", "words")
WORD_STYLES = ("karaoke", "active", "words")          # צריכים זמן לכל מילה
DEFAULT_HIGHLIGHT_COLOR = "#FFD400"
WORDS_PER_GROUP, WORDS_GROUP_CHARS = 3, 18
WHISPER_MODEL_SIZES = ("tiny", "base", "small", "medium", "large-v3")

SRT_HEADER_INVALID_CHARS = ["\\", "'"]

# item: עיצוב כתוביות - מיקום נבחר מדבר עם ASS Alignment (מספרי הנומפאד,
# ראו תיעוד libass) - רק שלושת המיקומים הכי שימושיים לכתוביות (לא כל 9
# האפשרויות של ASS, שרובן לא הגיוניות לכתוביות רגילות).
_POSITION_TO_ALIGNMENT = {"bottom": 2, "top": 8, "center": 5}


def _hex_to_ass_color(hex_color):
    """ממיר צבע hex רגיל (RGB, עם/בלי '#', למשל "#FFFF00") לפורמט צבע ASS
    (&HAABBGGRR - סדר בתים הפוך, alpha=00 קבוע = אטום) - כדי לחשוף צבע
    כתוביות כ-hex רגיל/מוכר ב-CLI, במקום לדרוש מהמשתמש להקליד את הפורמט
    ההפוך-בתים הלא-אינטואיטיבי של ASS ידנית. ValueError על קלט לא תקין."""
    text = hex_color.strip().lstrip("#")
    if len(text) != 6:
        raise ValueError(f"צבע hex לא תקין (צריך בדיוק 6 ספרות): {hex_color!r}")
    r, g, b = text[0:2], text[2:4], text[4:6]
    try:
        int(r, 16), int(g, 16), int(b, 16)
    except ValueError:
        raise ValueError(f"צבע hex לא תקין: {hex_color!r}")
    return f"&H00{b}{g}{r}".upper()


def _position_to_alignment(position):
    """ValueError עם רשימת האפשרויות התקינות על מיקום לא מוכר - עדיף כישלון
    מיידי וברור מאשר ffmpeg שנכשל מאוחר יותר עם שגיאת force_style עמומה."""
    try:
        return _POSITION_TO_ALIGNMENT[position]
    except KeyError:
        raise ValueError(f"מיקום כתוביות לא מוכר: {position!r} (אפשרויות: {', '.join(_POSITION_TO_ALIGNMENT)})")


def build_caption_force_style(font_name="Arial", font_size=16, font_color="#FFFFFF", position="bottom", style="classic"):
    """מחרוזת force_style של libass לכתוביות - מקור-אמת יחיד לשריפה האמיתית
    (burn_captions) ולכתובית-לדוגמה בתצוגה המקדימה של עורך-העל (item 40, גל 4
    של 102-ההצעות) - כדי שהתצוגה המקדימה תראה בדיוק את אותו עיצוב. style (גל 7)
    מוסיף וריאציות; "classic" זהה בדיוק למחרוזת המקורית."""
    alignment = _position_to_alignment(position)
    ass_color = _hex_to_ass_color(font_color)
    if style not in CAPTION_STYLES:
        raise ValueError(f"סגנון כתוביות לא מוכר: {style!r} (אפשרויות: {', '.join(CAPTION_STYLES)})")
    head = f"FontName={font_name},FontSize={font_size},PrimaryColour={ass_color}"
    # Encoding=-1: libass קובע את כיוון השורה לפי הטקסט ומסדר אותה כיחידה אחת. בלעדיו סימן פיסוק בעברית עבר לצד הלא נכון,
    # וכל צבע באמצע השורה (קריוקי, הדגשה) הפך את סדר המילים
    tail = f"Alignment={alignment},MarginV=60,Encoding=-1"
    if style in ("bold", "active", "words"):
        return f"{head},Bold=1,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=1,{tail}"
    if style == "outline":
        return f"{head},OutlineColour=&H00000000,BorderStyle=1,Outline=4,Shadow=0,{tail}"
    if style == "box":
        return f"{head},OutlineColour=&H80000000,BackColour=&H80000000,BorderStyle=3,Outline=6,Shadow=0,{tail}"
    if style == "karaoke":
        # \kf ממלא מ-SecondaryColour (לבן) ל-PrimaryColour (צבע ההדגשה) מילה-מילה.
        return f"{head},SecondaryColour=&H00FFFFFF,Bold=1,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=1,{tail}"
    return f"{head},OutlineColour=&H00000000,BorderStyle=1,Outline=2,{tail}"


def edited_captions_path(captions_dir, source_video_path):
    """item 70 (עורך תמלול): נתיב התמלול הערוך לקובץ-מקור - לפי sha1 של הנתיב
    המלא (לא שם-הקובץ בלבד - שני קבצים באותו שם בתיקיות שונות לא יתנגשו).
    אותה פונקציה בדיוק בשרת הווב (שכותב) ובסקריפט (שקורא)."""
    key = hashlib.sha1(os.path.normcase(os.path.abspath(source_video_path)).encode("utf-8")).hexdigest()
    return os.path.join(captions_dir, key + ".srt")


def write_srt(segments, srt_path):
    """segments: [{start, end, text}] -> קובץ SRT (שורות ריקות מדולגות)."""
    with open(srt_path, "w", encoding="utf-8") as f:
        index = 1
        for seg in segments:
            text = str(seg.get("text", "")).strip()
            if not text:
                continue
            f.write(f"{index}\n{_format_srt_timestamp(float(seg['start']))} --> {_format_srt_timestamp(float(seg['end']))}\n{text}\n\n")
            index += 1


def _text_width(text):
    """אורך תצוגה במספר תווים: סימני ניקוד/שילוב (למשל ניקוד עברי) לא תופסים מקום בשורה, אז לא נספרים."""
    return sum(1 for char in text if not unicodedata.combining(char))


def wrap_caption_text(text, max_chars):
    """item (שבירת שורות בכתוביות): שובר כל שורה של כתובית לשורות של עד max_chars תווים - בכל פעם ברווח האחרון
    שלפני הגבול. לעולם לא באמצע מילה: מילה ארוכה מהגבול נשארת לבדה בשורה שלה. שורות שכבר קיימות
    בטקסט (תמלול ערוך) נשברות כל אחת לחוד. max_chars <= 0 = כבוי, הטקסט חוזר כמו שהוא."""
    try:
        limit = int(max_chars or 0)
    except (TypeError, ValueError):
        return text
    if limit <= 0:
        return text
    lines = []
    for line in str(text).split("\n"):
        words = line.split()
        if _text_width(line) <= limit or len(words) < 2:
            lines.append(line)
            continue
        current = words[0]
        for word in words[1:]:
            if _text_width(current) + 1 + _text_width(word) <= limit:
                current += " " + word
            else:
                lines.append(current)
                current = word
        lines.append(current)
    return "\n".join(lines)


_SRT_TIME_RE = re.compile(r"(\d+):(\d{2}):(\d{2})[,.](\d{1,3})")


def _parse_srt_time(text):
    match = _SRT_TIME_RE.search(text)
    if not match:
        raise ValueError(f"זמן SRT לא תקין: {text!r}")
    h, m, s_, ms = match.groups()
    return int(h) * 3600 + int(m) * 60 + int(s_) + int(ms.ljust(3, "0")) / 1000


def parse_srt(text):
    """תוכן SRT -> [{start, end, text}] (לעורך התמלול בווב)."""
    segments = []
    for block in re.split(r"\r?\n\s*\r?\n", text.strip()):
        lines = [ln for ln in block.splitlines() if ln.strip()]
        timing_index = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if timing_index is None:
            continue
        start_text, end_text = lines[timing_index].split("-->", 1)
        segments.append({"start": _parse_srt_time(start_text), "end": _parse_srt_time(end_text), "text": "\n".join(lines[timing_index + 1:])})
    return segments


def wrap_srt_file(src_path, dst_path, max_chars):
    """עותק של קובץ SRT עם כל כתובית שבורה לשורות של עד max_chars תווים (wrap_caption_text). נועד לשריפה
    בלבד - קבצי SRT/VTT שמיוצאים לצד הסרטון נשארים בלי שבירה, כי נגני הווידאו עוטפים בעצמם."""
    with open(src_path, encoding="utf-8") as src:
        segments = parse_srt(src.read())
    write_srt([{**seg, "text": wrap_caption_text(seg["text"], max_chars)} for seg in segments], dst_path)


def srt_to_vtt(srt_text):
    """SRT -> WebVTT (item 69): כותרת WEBVTT, נקודה במקום פסיק בחותמות-הזמן, בלי מספרי-קיו."""
    out = ["WEBVTT", ""]
    for seg in parse_srt(srt_text):
        out.append(f"{_format_srt_timestamp(seg['start']).replace(',', '.')} --> {_format_srt_timestamp(seg['end']).replace(',', '.')}")
        out.append(seg["text"])
        out.append("")
    return "\n".join(out)


def _format_ass_timestamp(seconds):
    cs = int(round(max(0.0, seconds) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s_, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s_:02d}.{cs:02d}"


# --- מילים, הדגשה וזמנים (28.12.2026, 2.5) ---

_MARK_RE = re.compile(r"\*(\S(?:[^*\n]*?\S)?)\*")          # *מילה* בעורך התמלול = הדגשה


def strip_marks(text):
    return _MARK_RE.sub(r"\1", str(text))


def _plain(word):
    """מילה להשוואה: בלי פיסוק בקצוות, בלי ניקוד ובלי הבדל בין אותיות גדולות לקטנות."""
    text = "".join(char for char in str(word) if not unicodedata.combining(char))
    return re.sub(r"^[^\w]+|[^\w]+$", "", text).casefold()


def parse_keywords(text):
    """"בוס, last hit" -> רשימת ביטויים, כל אחד רשימת מילים. פסיק או שורה חדשה מפרידים."""
    phrases = ([_plain(word) for word in part.split()] for part in re.split(r"[,\n]", str(text or "")))
    return [phrase for phrase in ([word for word in words if word] for words in phrases) if phrase][:60]


def segment_words(segment):
    """[{word, start, end, hot, line}] - המילים של כתובית. בלי זמני מילים (תמלול ערוך) הזמן מתחלק לפי אורך המילה.
    hot = סומנה בכוכביות; line = מספר השורה בטקסט המקורי."""
    start, end = float(segment["start"]), float(segment["end"])
    if segment.get("words"):
        return [{"word": str(w["word"]).strip(), "start": float(w["start"]), "end": float(w["end"]), "hot": False, "line": 0}
                for w in segment["words"] if str(w["word"]).strip()]
    out = []
    for line_index, line in enumerate(str(segment.get("text", "")).split("\n")):
        position = 0
        for match in [*_MARK_RE.finditer(line), None]:
            before = line[position:match.start() if match else len(line)]
            glued = bool(match) and bool(before) and not before[-1].isspace()
            out += [{"word": word, "hot": False, "line": line_index} for word in before.split()]
            if not match:
                break
            marked = [{"word": word, "hot": True, "line": line_index} for word in match.group(1).split()]
            if glued and out:                                          # "(*בום*" - הסימן נשאר צמוד למילה
                marked[0]["word"] = out.pop()["word"] + marked[0]["word"]
            position = match.end()
            tail = re.match(r"\S+", line[position:])
            if tail and "*" not in tail.group():
                marked[-1]["word"] += tail.group()
                position += tail.end()
            out += marked
    weights = [_text_width(word["word"]) + 1 for word in out]
    clock, total = start, sum(weights) or 1
    for word, weight in zip(out, weights):
        word["start"] = clock
        clock += (end - start) * weight / total
        word["end"] = clock
    return out


def mark_keywords(words, keywords):
    """מסמן hot למילים ששייכות לביטוי מהרשימה. ביטוי של כמה מילים מסומן רק כשכולן מופיעות ברצף."""
    plain = [_plain(word["word"]) for word in words]
    for phrase in keywords:
        for i in range(len(words) - len(phrase) + 1):
            if plain[i:i + len(phrase)] == phrase:
                for word in words[i:i + len(phrase)]:
                    word["hot"] = True
    return words


def break_lines(words, max_chars):
    """מעדכן את line לפי max_chars, באותו כלל של wrap_caption_text (לעולם לא באמצע מילה)."""
    line, width, previous = 0, 0, None
    for word in words:
        size = _text_width(word["word"])
        if previous is not None and (word["line"] != previous or (max_chars and width + 1 + size > max_chars)):
            line, width = line + 1, 0
        width += size + (1 if width else 0)
        previous, word["line"] = word["line"], line
    return words


def to_output_time(segments, trim_start=0.0, duration=None, removed=(), speed=1.0):
    """תמלול ערוך נכתב בזמן של קובץ המקור; הכתוביות נשרפות על הפלט. מזיז את הזמנים לפי מה שהרינדור עשה: תחילת החיתוך,
    טווחים שהוסרו (בזמן הקטע, אחרי החיתוך) ומהירות. כתובית שכולה הוסרה נעלמת."""
    merged = []
    for a, b in sorted((max(0.0, float(a)), float(b)) for a, b in removed):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        elif b > a:
            merged.append([a, b])

    def move(t):
        t = max(0.0, t - trim_start)
        if duration is not None:
            t = min(t, duration)
        return (t - sum(min(t, b) - a for a, b in merged if a < t)) / (speed or 1.0)
    out = []
    for segment in segments:
        start, end = move(float(segment["start"])), move(float(segment["end"]))
        if end - start >= 0.05:
            out.append({**segment, "start": start, "end": end})
    return out


def _ass_text(text):
    return str(text).replace("\\", "/").replace("{", "(").replace("}", ")")


def _inline_color(hex_color):
    return "\\1c&H" + _hex_to_ass_color(hex_color)[4:] + "&"


def _dialogue(start, end, text):
    return f"Dialogue: 0,{_format_ass_timestamp(start)},{_format_ass_timestamp(end)},Default,,0,0,0,,{text}"


def _word_events(words, end, style, color, highlight):
    """שורות ה-Dialogue של כתובית אחת. ההדגשה היא צבע בלבד: שינוי גודל היה מזיז את שאר השורה בכל מילה."""
    on, off = "{" + _inline_color(highlight) + "}", "{" + _inline_color(color) + "}"

    def join(items, painted, prefix=lambda word: ""):
        text = ""
        for i, word in enumerate(items):
            gap = "" if i == 0 else "\\N" if word["line"] != items[i - 1]["line"] else " "
            body = prefix(word) + _ass_text(word["word"])
            text += gap + (on + body + off if painted(word) else body)
        return text
    if style == "active":
        starts = [word["start"] for word in words] + [end]
        # המילים מודגשות בזמן שהן נאמרות; מילות המפתח נשארות צבועות כל הזמן
        return [_dialogue(starts[i], max(starts[i] + 0.02, starts[i + 1]), join(words, lambda w, now=word: w is now or w["hot"]))
                for i, word in enumerate(words)]
    if style == "words":
        groups = [[words[0]]]
        for word in words[1:]:
            size = sum(_text_width(w["word"]) + 1 for w in groups[-1]) + _text_width(word["word"])
            if len(groups[-1]) >= WORDS_PER_GROUP or size > WORDS_GROUP_CHARS or word["start"] - groups[-1][-1]["end"] > 0.6:
                groups.append([])
            groups[-1].append(word)
        out = []
        for i, group in enumerate(groups):
            until = min(groups[i + 1][0]["start"], group[-1]["end"] + 0.6) if i + 1 < len(groups) else max(end, group[-1]["end"])
            flat = [{**word, "line": 0} for word in group]
            out.append(_dialogue(group[0]["start"], max(group[0]["start"] + 0.05, until),
                                 "{\\fscx80\\fscy80\\t(0,90,\\fscx100\\fscy100)}" + join(flat, lambda w: w["hot"])))
        return out
    if style == "karaoke":
        # \k סופר מתחילת השורה: גם ההפסקות בין המילים נכנסות, אחרת הצביעה מקדימה את הדיבור
        clock, gaps = words[0]["start"], {}
        for word in words:
            gaps[id(word)] = max(0, int(round((word["start"] - clock) * 100)))
            clock = max(clock, word["end"])

        def timing(word):
            pause = f"{{\\k{gaps[id(word)]}}}" if gaps[id(word)] else ""
            # \kf ממלא תמיד משמאל לימין - הפוך בעברית ובערבית. שם המילה נצבעת כולה כשהיא מתחילה (\k)
            fill = "k" if any(unicodedata.bidirectional(char) in ("R", "AL") for char in word["word"]) else "kf"
            return pause + f"{{\\{fill}{max(1, int(round((word['end'] - word['start']) * 100)))}}}"
        return [_dialogue(words[0]["start"], max(end, words[-1]["end"]), join(words, lambda w: w["hot"], timing))]
    return [_dialogue(words[0]["start"], end, join(words, lambda w: w["hot"]))]


def write_styled_ass(segments, ass_path, style="classic", color="#FFFFFF", highlight=DEFAULT_HIGHLIGHT_COLOR, keywords=(), max_chars=0):
    """קובץ ASS לסגנונות שעובדים לפי מילה (WORD_STYLES), ולכל סגנון כשיש מילים מודגשות. הגופן, הצבע והמיקום מגיעים
    מ-force_style בזמן השריפה, על אותו קנבס (384x288) ש-ffmpeg נותן ל-SRT - ולכן הגודל זהה."""
    lines = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 384", "PlayResY: 288", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,Arial,16,&H0000FFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,3,1,2,10,10,60,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for segment in segments:
        words = break_lines(mark_keywords(segment_words(segment), keywords), max_chars)
        if words:
            lines += _word_events(words, float(segment["end"]), style, color, highlight)
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def escape_subtitles_path(path):
    """ffmpeg's subtitles filter דורש escaping לנתיב Windows (":" ו-"\\")."""
    return path.replace("\\", "/").replace(":", "\\:")


def write_sample_srt(srt_path, text, duration_seconds):
    """קובץ SRT עם כתובית אחת לאורך כל duration_seconds - לתצוגה מקדימה בלבד
    (תמלול Whisper אמיתי איטי מדי בשביל פריים בודד)."""
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write(f"1\n{_format_srt_timestamp(0)} --> {_format_srt_timestamp(max(1.0, duration_seconds))}\n{text}\n\n")


def _format_srt_timestamp(seconds):
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def transcribe_segments(video_path, translate_to_english=False, language=None, model_size=None, word_timestamps=False):
    """תמלול Whisper -> [{start, end, text, words:[{start, end, word}]}]. משמש
    את השריפה וגם את עורך התמלול בווב (item 70). language=None = זיהוי אוטומטי;
    word_timestamps (karaoke) מבקש חותמת-זמן לכל מילה."""
    from faster_whisper import WhisperModel

    # "cpu" בכוונה, לא "auto"/"cuda": NVENC (רינדור) וה-cuBLAS/cuDNN הדרושים ל-CTranslate2
    # הם ערימות ריצה שונות של NVIDIA - מחשב עם NVENC תקין יכול עדיין לא להחזיק את
    # ה-DLLs הדרושים ל-GPU inference, וזה נכשל בצורה לא ברורה. CPU עם מודל "small"
    # מהיר מספיק לקליפים קצרים ותמיד עובד.
    model = WhisperModel(model_size or WHISPER_MODEL_SIZE, device="cpu", compute_type="int8")
    # task="translate" הוא היכולת המובנית של Whisper עצמו - מתרגם מכל שפת-מקור
    # שזוהתה ל**אנגלית בלבד** (לא כל שפת-יעד; זו המגבלה של Whisper, לא שלנו) -
    # item: כתוביות באנגלית להרחבת קהל, בלי תלות בשירות תרגום חיצוני נוסף.
    kwargs = {"beam_size": 5, "task": "translate" if translate_to_english else "transcribe"}
    if language:
        kwargs["language"] = language
    if word_timestamps:
        kwargs["word_timestamps"] = True
    segments, _info = model.transcribe(video_path, **kwargs)
    result = []
    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue
        words = [{"start": w.start, "end": w.end, "word": w.word} for w in (getattr(seg, "words", None) or [])]
        result.append({"start": seg.start, "end": seg.end, "text": text, "words": words})
    return result


def _transcribe_to_srt(video_path, srt_path, translate_to_english=False, language=None, model_size=None):
    write_srt(transcribe_segments(video_path, translate_to_english=translate_to_english, language=language, model_size=model_size), srt_path)


def burn_captions(
    video_path, ffmpeg_exe="ffmpeg", translate_to_english=False,
    font_name="Arial", font_size=16, font_color="#FFFFFF", position="bottom",
    video_codec_args=None, hdr_output_args=None,
    style="classic", language=None, model_size=None, export_formats="", burn=True, srt_override_path=None,
    max_chars=0, keywords="", highlight_color=DEFAULT_HIGHLIGHT_COLOR, retime=None,
):
    """
    max_chars (שבירת שורות): > 0 שובר כל כתובית שנשרפת לשורות של עד כך וכך תווים, ברווח האחרון לפני
    הגבול (wrap_caption_text); 0 = כבוי. קובצי SRT/VTT שמיוצאים (export_formats) נשארים בלי שבירה.

    style/language/model_size (גל 7, items 71-72): סגנון/שפה/גודל-מודל. export_formats
    ("srt"/"vtt"/"both", item 69) שומר קובץ כתוביות לצד הווידאו; burn=False = רק ייצוא.
    srt_override_path (item 70, עורך תמלול): תמלול ערוך שמחליף את התמלול האוטומטי
    (בלי Whisper בכלל). לסגנונות שעובדים לפי מילה הזמן של כל מילה מוערך אז לפי האורך שלה.
    keywords ("בוס, last hit") וגם *מילה* בתמלול הערוך נצבעות ב-highlight_color. retime (28.12.2026) - פונקציה
    שמזיזה את התמלול הערוך מזמן המקור לזמן הפלט (to_output_time).

    מתמלל את video_path ושורף כתוביות ישירות לתוכו (משנה במקום). מחזיר את אותו
    נתיב אם הצליח. זורק חריגה אם נכשל - הקורא אמור להתייחס לזה כתכונה אופציונלית.
    translate_to_english=True מתרגם את הכתוביות לאנגלית (task="translate" של
    Whisper עצמו) במקום לתמלל בשפת-המקור כמו שהיא.

    font_name/font_size/font_color/position (item: עיצוב כתוביות) - מותאמים
    אישית במקום סגנון קבוע יחיד. font_color מתקבל כ-hex רגיל (למשל "#FFFF00")
    ומומר ל-ASS פנימית (ראו _hex_to_ass_color). position: "bottom"/"top"/"center".

    video_codec_args/hdr_output_args (item: שימור הגדרות HDR - תיקון) - בלי
    אלה, שריפת הכתוביות (שהיא re-encode נפרד) מקודדת מחדש עם ברירת המחדל
    הגלובלית של ffmpeg (בד"כ libx264/8-bit/SDR) - זה היה דורס בשקט קודק
    hevc_nvenc/av1_nvenc שנבחר לרינדור המקורי, וגם מוחק לגמרי מטא-דאטת HDR
    אם video_path כבר עבר HDR pass-through (נמצא תוך כדי הוספת עיצוב
    הכתוביות - video_editor.py השתמש בפונקציה הזו כבר, בלי לדעת שהיא לא
    שומרת קודק/HDR בכלל). None (ברירת מחדל) משאיר את ההתנהגות הישנה - קוראים
    קיימים שלא מעבירים את זה (rocket_shorts_publisher.py, תמיד h264) לא מושפעים.
    """
    from utils.shared.subprocess_flags import NO_WINDOW_FLAGS

    with tempfile.TemporaryDirectory() as tmp_dir:
        srt_path = os.path.join(tmp_dir, "captions.srt")
        subtitle_path = srt_path
        phrases = parse_keywords(keywords)
        segments = None
        if srt_override_path:
            with open(srt_override_path, encoding="utf-8") as src:
                edited = parse_srt(src.read())
            segments = retime(edited) if retime else edited
            write_srt([{**seg, "text": strip_marks(seg["text"])} for seg in segments], srt_path)
        elif style in WORD_STYLES or phrases:
            segments = transcribe_segments(video_path, translate_to_english=translate_to_english, language=language, model_size=model_size,
                                           word_timestamps=style in WORD_STYLES)
            write_srt(segments, srt_path)
        else:
            # kwargs נוספים רק כשבאמת שונים מברירת המחדל - שומר תאימות לקוראים/fakes קיימים
            extra = {}
            if language:
                extra["language"] = language
            if model_size and model_size != WHISPER_MODEL_SIZE:
                extra["model_size"] = model_size
            _transcribe_to_srt(video_path, srt_path, translate_to_english=translate_to_english, **extra)
        marked = segments is not None and any(_MARK_RE.search(str(seg.get("text", ""))) for seg in segments)
        if segments and (style in WORD_STYLES or phrases or (srt_override_path and marked)):
            subtitle_path = os.path.join(tmp_dir, "captions.ass")
            write_styled_ass(segments, subtitle_path, style, font_color, highlight_color, phrases, max_chars)

        if not os.path.exists(srt_path) or os.path.getsize(srt_path) == 0:
            raise RuntimeError("לא זוהה דיבור/טקסט לתמלול בסרטון")

        stem = os.path.splitext(video_path)[0]
        if export_formats in ("srt", "both"):
            shutil.copyfile(srt_path, stem + ".srt")
        if export_formats in ("vtt", "both"):
            with open(srt_path, encoding="utf-8") as src, open(stem + ".vtt", "w", encoding="utf-8") as dst:
                dst.write(srt_to_vtt(src.read()))
        if not burn:
            return video_path

        if max_chars and subtitle_path == srt_path:  # קובץ ASS כבר נשבר לשורות בכתיבה
            wrapped_path = os.path.join(tmp_dir, "captions_wrapped.srt")
            wrap_srt_file(srt_path, wrapped_path, max_chars)
            subtitle_path = wrapped_path
        escaped_srt = escape_subtitles_path(subtitle_path)
        # הפלט הזמני נכתב *ליד* הווידאו, לא ב-tmp_dir: os.replace לא יכול להעביר בין
        # כוננים (%TEMP% ב-C: ו-workspace ב-E: -> WinError 17, והכתוביות לא נשרפו
        # בכלל). אותה סיומת כמו המקור, כדי ש-ffmpeg יבחר את אותו muxer (mkv נשאר mkv).
        video_dir, video_name = os.path.split(os.path.abspath(video_path))
        stem_name, ext = os.path.splitext(video_name)
        temp_output = os.path.join(video_dir, f".{stem_name}.captioning{ext or '.mp4'}")

        style = build_caption_force_style(font_name, font_size, font_color, position, style)
        cmd = [ffmpeg_exe, "-y", "-i", video_path, "-vf", f"subtitles='{escaped_srt}':force_style='{style}'"]
        cmd += list(video_codec_args) if video_codec_args else []
        cmd += ["-c:a", "copy"]
        cmd += list(hdr_output_args) if hdr_output_args else []
        cmd += [temp_output]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW_FLAGS)

        if result.returncode != 0 or not os.path.exists(temp_output) or os.path.getsize(temp_output) == 0:
            if os.path.exists(temp_output):
                os.remove(temp_output)
            raise RuntimeError(f"שריפת הכתוביות נכשלה: {result.stderr[-500:]}")

        os.replace(temp_output, video_path)

    return video_path
