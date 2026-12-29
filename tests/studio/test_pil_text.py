# tests/studio/test_pil_text.py
#
# 2.5: כותרות הסרטון השנתי בעברית יצאו עם אותיות הפוכות בכל מילה - Pillow בלי libraqm לא מטפל בכיוון.
import pytest

from utils.media import pil_text


@pytest.fixture(autouse=True)
def without_raqm(monkeypatch):
    monkeypatch.setattr(pil_text.features, "check", lambda name: False)


@pytest.mark.parametrize("text, drawn", [
    ("השנה שלך", "ךלש הנשה"),
    ("שעות משחק (Rocket League)", "(Rocket League) קחשמ תועש"),
    ("קליפ 3.mp4", "3.mp4 פילק"),
    ("Rocket League - 100%", "Rocket League - 100%"),
    ("", ""),
])
def test_hebrew_is_reordered_for_drawing_and_latin_stays(text, drawn):
    assert pil_text.visual_order(text) == drawn


def test_nothing_is_reordered_when_pillow_does_it_itself(monkeypatch):
    monkeypatch.setattr(pil_text.features, "check", lambda name: name == "raqm")
    assert pil_text.visual_order("השנה שלך") == "השנה שלך"
