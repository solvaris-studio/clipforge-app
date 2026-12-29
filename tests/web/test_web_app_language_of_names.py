# tests/web/test_web_app_language_of_names.py
#
# 2.5: שמות של סקריפטים ובדיקות מהשרת הגיעו בשפת ההתקנה גם כשבדף נבחרה שפה אחרת.
import re

import pytest

from tests.web_app_support import client
from utils.shared import ui_catalog
from utils.shared.i18n import active_language, request_language
from utils.shared.state import state

HEBREW = re.compile("[\u0590-\u05ff]")


@pytest.mark.parametrize("url, field", [("/api/scripts", "name"), ("/api/scripts", "description"), ("/api/diagnostics", "name")])
def test_the_names_follow_the_language_of_the_page(monkeypatch, url, field):
    monkeypatch.setattr(state, "language", "he")
    hebrew, spanish = ([row[field] for row in client.get(url, params={"lang": code}).json()] for code in ("he", "es"))
    assert all(HEBREW.search(text) for text in hebrew if "FF" not in text) and not [text for text in spanish if HEBREW.search(text)]
    assert [row[field] for row in client.get(url).json()] == hebrew      # בלי שפה - שפת ההתקנה
    assert [row[field] for row in client.get(url, params={"lang": "../x"}).json()] == hebrew


def test_the_language_of_a_request_does_not_leak(monkeypatch):
    monkeypatch.setattr(state, "language", "de")
    with pytest.raises(ValueError), request_language("ar"):
        assert active_language() == "ar"
        raise ValueError
    assert active_language() == "de"
    assert ui_catalog.normalize("ar") == "ar"
