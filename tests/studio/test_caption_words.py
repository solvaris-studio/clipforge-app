# tests/studio/test_caption_words.py
#
# 28.12.2026 (2.5): כתוביות לפי מילה (active / words / karaoke), מילים מודגשות, ותמלול ערוך שנשאר צמוד לדיבור גם אחרי
# חיתוך, הסרת שקט ושינוי מהירות.
import re
import subprocess

import numpy as np
import pytest

from entrypoints import web_app
from tests.media_support import needs_ffmpeg
from utils.media import captions
from utils.shared.ffmpeg_locator import get_ffmpeg_exe

GOLD = "{\\1c&H00D4FF&}"
WHITE = "{\\1c&HFFFFFF&}"


def _events(tmp_path, segments, style, **kwargs):
    path = tmp_path / "c.ass"
    captions.write_styled_ass(segments, str(path), style, **kwargs)
    return [line.split(",", 9) for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("Dialogue")]


def _words(text, start, end):
    return captions.segment_words({"start": start, "end": end, "text": text})


def test_word_times_are_estimated_from_their_length():
    words = _words("go forward", 1.0, 2.1)
    assert [(w["word"], round(w["start"], 2), round(w["end"], 2)) for w in words] == [("go", 1.0, 1.3), ("forward", 1.3, 2.1)]


def test_marked_words_lose_the_stars_and_keep_their_punctuation():
    words = _words("what a (*last hit*)! 2 * 3", 0, 1)
    assert [w["word"] for w in words] == ["what", "a", "(last", "hit)!", "2", "*", "3"]
    assert [w["word"] for w in words if w["hot"]] == ["(last", "hit)!"]
    assert captions.strip_marks("what a (*last hit*)! 2 * 3") == "what a (last hit)! 2 * 3"


def test_a_keyword_matches_without_case_or_punctuation_and_a_phrase_only_as_a_whole():
    words = captions.mark_keywords(_words("Boss! the last boss, last HIT.", 0, 1), captions.parse_keywords("boss, last hit"))
    assert [w["word"] for w in words if w["hot"]] == ["Boss!", "boss,", "last", "HIT."]


def test_the_spoken_word_is_painted_one_after_the_other(tmp_path):
    events = _events(tmp_path, [{"start": 0, "end": 1.2, "text": "aaa bbb ccc"}], "active")
    assert [e[1] for e in events] == ["0:00:00.00", "0:00:00.40", "0:00:00.80"]
    assert [e[9] for e in events] == [f"{GOLD}aaa{WHITE} bbb ccc", f"aaa {GOLD}bbb{WHITE} ccc", f"aaa bbb {GOLD}ccc{WHITE}"]


def test_short_groups_replace_each_other_without_overlap(tmp_path):
    events = _events(tmp_path, [{"start": 0, "end": 2, "text": "one two three four five"}], "words")
    assert [re.sub(r"{[^}]*}", "", e[9]) for e in events] == ["one two three", "four five"]
    assert events[0][2] == events[1][1] and events[1][2] == "0:00:02.00"


def test_karaoke_waits_through_a_pause_between_words(tmp_path):
    words = [{"start": 1, "end": 1.4, "word": "hi"}, {"start": 2, "end": 2.5, "word": "there"}]
    (event,) = _events(tmp_path, [{"start": 0.5, "end": 2.5, "text": "hi there", "words": words}], "karaoke")
    assert event[1] == "0:00:01.00" and event[9] == "{\\kf40}hi {\\k60}{\\kf50}there"


def test_text_cannot_inject_styling(tmp_path):
    (event,) = _events(tmp_path, [{"start": 0, "end": 1, "text": "{\\an8}hi"}], "classic")
    assert event[9] == "(/an8)hi"


def test_an_edited_transcript_follows_the_cuts():
    moved = captions.to_output_time([{"start": 5, "end": 6, "text": "cut away"}, {"start": 12, "end": 14, "text": "a"}, {"start": 16, "end": 17, "text": "gone"},
                                     {"start": 20, "end": 22, "text": "b"}], trim_start=10, duration=11, removed=[(5, 8), (6, 9)], speed=2)
    assert [(s["text"], s["start"], s["end"]) for s in moved] == [("a", 1, 2), ("b", 3, 3.5)]


def _burn(tmp_path, monkeypatch, text, **kwargs):
    video, srt = tmp_path / "v.mp4", tmp_path / "e.srt"
    subprocess.run([get_ffmpeg_exe(), "-y", "-v", "error", "-f", "lavfi", "-i", "color=0x202020:s=640x360:r=10:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)], check=True)
    captions.write_srt([{"start": 0, "end": 2, "text": text}], str(srt))
    captions.burn_captions(str(video), ffmpeg_exe=get_ffmpeg_exe(), srt_override_path=str(srt), font_size=30, **kwargs)
    raw = subprocess.run([get_ffmpeg_exe(), "-v", "error", "-i", str(video), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 360, 640, 3).astype(int)
    return (frames[..., 0] > 180) & (frames[..., 1] > 140) & (frames[..., 2] < 90)                  # הצבע הזהוב


@needs_ffmpeg
@pytest.mark.parametrize("style", ["classic", "box", "active", "words", "karaoke"])
def test_the_highlight_is_really_drawn(tmp_path, monkeypatch, style):
    gold = _burn(tmp_path, monkeypatch, "wow *BOSS* down", style=style, export_formats="srt")
    assert gold[10].sum() > 50
    assert "*" not in (tmp_path / "v.srt").read_text(encoding="utf-8")


@needs_ffmpeg
def test_without_a_highlight_nothing_is_painted(tmp_path, monkeypatch):
    assert _burn(tmp_path, monkeypatch, "wow BOSS down", style="bold").sum() == 0


@needs_ffmpeg
def test_the_spoken_word_moves_along_the_line(tmp_path, monkeypatch):
    gold = _burn(tmp_path, monkeypatch, "first middle final", style="active")
    centers = [np.argwhere(gold[index])[:, 1].mean() for index in (2, 10, 18)]
    assert centers == sorted(centers) and centers[2] - centers[0] > 100


@needs_ffmpeg
@pytest.mark.parametrize("style", ["classic", "active"])
def test_a_colour_does_not_reverse_a_hebrew_line(tmp_path, monkeypatch, style):
    gold = _burn(tmp_path, monkeypatch, "*שלום* לכל הצופים" if style == "classic" else "שלום לכל הצופים", style=style)
    assert np.argwhere(gold[2])[:, 1].mean() > 340                                 # המילה הראשונה מימין


def test_karaoke_does_not_fill_hebrew_from_its_end(tmp_path):
    words = [{"start": 0, "end": 0.5, "word": "שלום"}, {"start": 0.5, "end": 1, "word": "GG"}]
    (event,) = _events(tmp_path, [{"start": 0, "end": 1, "text": "", "words": words}], "karaoke")
    assert event[9] == "{\\k50}שלום {\\kf50}GG"


def test_the_studio_sends_keywords_and_colour():
    base = {"keep_audio": True, "captions": True}
    args = web_app._build_extra_args("video_editor.py", {**base, "caption_style": "active", "caption_keywords": "-boss,\n last hit ,", "caption_highlight_color": "#00FF00"})
    assert "--caption-keywords=-boss, last hit" in args and args[args.index("--caption-highlight-color") + 1] == "#00FF00"
    plain = web_app._build_extra_args("video_editor.py", {**base, "caption_keywords": " , ", "caption_highlight_color": "red"})
    assert not any(str(a).startswith(("--caption-keywords", "--caption-highlight")) for a in plain)


def test_suggested_words_must_be_in_the_captions():
    from utils.media import caption_keywords
    lines = [{"start": 0, "end": 1, "text": "The *BOSS* is down"}, {"start": 1, "end": 2, "text": "one more last hit!"}]
    asked = []

    def ask(prompt):
        asked.append(prompt)
        return '```json\n["boss", "Last hit", "BOSS", "dragon", 7, "more one"]\n```'
    assert caption_keywords.suggest(lines, ask) == {"words": ["boss", "last hit"]}
    assert "The BOSS is down" in asked[0]
    assert "error" in caption_keywords.suggest(lines, lambda prompt: "sorry")


# --- דפדפן ---

ROW = "#veTranscriptRows .ve-transcript-row"


@pytest.fixture
def transcript(editor_page):
    page = editor_page
    page.evaluate("() => openVeTranscriptDialog()")
    page.evaluate("() => _veRenderTranscript([{start: 1, end: 3, text: 'the last boss'}, {start: 3, end: 4, text: 'is down'}])")
    return page


def _rows(page):
    return page.evaluate("() => _veCollectTranscript().map(s => [Math.round(s.start * 100) / 100, Math.round(s.end * 100) / 100, s.text])")


def _cursor(page, row, at):
    page.evaluate("([row, at]) => document.querySelectorAll('#veTranscriptRows .ve-tr-text')[row].setSelectionRange(at, at)", [row, at])


def test_browser_a_word_is_highlighted_and_released(transcript):
    page = transcript
    _cursor(page, 0, 5)
    page.click(f"{ROW}:first-child .ve-tr-mark")
    assert _rows(page)[0][2] == "the *last* boss"
    page.click(f"{ROW}:first-child .ve-tr-mark")
    assert _rows(page)[0][2] == "the last boss"


def test_browser_lines_are_split_joined_replaced_and_shifted(transcript):
    page = transcript
    _cursor(page, 0, 8)
    page.click(f"{ROW}:first-child .ve-tr-split")
    assert _rows(page) == [[1, 2.33, "the last"], [2.33, 3, "boss"], [3, 4, "is down"]]
    page.click(f"{ROW}:nth-child(3) .ve-tr-merge")
    assert _rows(page) == [[1, 2.33, "the last"], [2.33, 4, "boss is down"]]
    page.fill("#veTranscriptFind", "boss")
    page.fill("#veTranscriptReplace", "dragon")
    page.evaluate("() => { replaceVeTranscript(); _veEl('veTranscriptShift').value = '-0.5'; shiftVeTranscript(); }")
    assert _rows(page) == [[0.5, 1.83, "the last"], [1.83, 3.5, "dragon is down"]]


def test_browser_suggested_words_join_the_ones_already_there(transcript, monkeypatch):
    from utils.media import caption_keywords
    from utils.shared import secrets_vault
    monkeypatch.setattr(secrets_vault, "get_secret", lambda name, *a, **k: "key")
    monkeypatch.setattr(caption_keywords, "suggest", lambda segments: {"words": ["boss", "down"]})
    page = transcript
    page.evaluate("() => { _veEl('veCaptionKeywords').value = 'gg, boss'; }")
    page.click("button[onclick^='suggestVeCaptionWords']")
    page.wait_for_function("() => _veEl('veCaptionKeywords').value === 'gg, boss, down'")
