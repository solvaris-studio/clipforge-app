# tests/infra/test_gemini_client.py
#
# 29.12.2026: google-genai 3 פונה כברירת מחדל ל-v1, ושם gemini-flash-latest לא קיים. השרת המזויף עונה 404 לכל גרסה
# אחרת, כמו גוגל, ולכן גם הבדיקות ב-test_gemini_fake_server.py נכשלות בלי הקיבוע.
import os
import re

from PIL import Image

from tests import PROJECT_ROOT
from tests.fake_gemini import FakeGemini
from utils.shared import gemini_client


def test_a_request_with_an_image_goes_to_v1beta(monkeypatch):
    with FakeGemini([("ok", "hello")]) as server:
        for name, value in server.env().items():
            monkeypatch.setenv(name, value)
        client = gemini_client.open_client("fake-key-for-tests")
        reply = client.models.generate_content(model="gemini-flash-latest", contents=[Image.new("RGB", (64, 36), "red"), "x"])
    assert reply.text == "hello"
    assert server.requests == ["/v1beta/models/gemini-flash-latest:generateContent"]


def test_gemini_is_opened_in_one_place_only():
    found = []
    for folder in ("src", "my_scripts"):
        for dirpath, _dirs, names in os.walk(os.path.join(PROJECT_ROOT, folder)):
            for name in names:
                path = os.path.join(dirpath, name)
                if name.endswith((".py", ".pyw")):
                    with open(path, encoding="utf-8") as f:
                        if re.search(r"\bgenai\.Client\(", f.read()):
                            found.append(name)
    assert found == ["gemini_client.py"]
