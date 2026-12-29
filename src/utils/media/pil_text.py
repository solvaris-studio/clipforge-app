# utils/media/pil_text.py
#
# Pillow בלי libraqm (כך בחבילות ל-Windows) מצייר את התווים משמאל לימין לפי הסדר בזיכרון, ולכן עברית יוצאת הפוכה.
# visual_order מסדר שורה אחת לציור: עברית הפוכה, ומילים לועזיות ומספרים כמו שהם.
import re

from PIL import features

_HEBREW = re.compile("[\u0590-\u05ff]")
_RUNS = re.compile("[^\\W\u0590-\u05ff](?:[^\u0590-\u05ff]*[^\\W\u0590-\u05ff])?|.", re.DOTALL)   # רצף לועזי/מספרי שלם, או תו אחד
_MIRROR = str.maketrans("()[]{}<>", ")(][}{><")


def visual_order(text):
    if not text or not _HEBREW.search(text) or features.check("raqm"):
        return text
    return "".join(run if len(run) > 1 else run.translate(_MIRROR) for run in reversed(_RUNS.findall(text)))
