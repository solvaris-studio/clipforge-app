"""The picture at the top of every README: docs/images/hero.webp (and docs/images/he/hero.webp with the Hebrew screens).

The studio, a finished Short and a data video, from the screenshots that dev/make_screenshots.py made. The background is
transparent, so the picture sits well on GitHub's light and dark pages. Run it after dev/make_screenshots.py.

    uv run python dev/make_hero.py
"""
import argparse
import base64
import io
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIZE = {"width": 1600, "height": 940}
MAX_BYTES = 700 * 1024

PAGE = """<!doctype html><meta charset="utf-8"><style>
@font-face { font-family: Heebo; src: url(data:font/woff2;base64,%(latin)s); font-weight: 100 900; }
@font-face { font-family: Heebo; src: url(data:font/woff2;base64,%(hebrew)s); font-weight: 100 900; unicode-range: U+0590-05FF; }
* { margin: 0; box-sizing: border-box; }
body { width: 1600px; height: 940px; position: relative; font-family: Heebo; }
.shot { position: absolute; overflow: hidden; background: #0b0c0f; border: 1px solid #39414f; box-shadow: 0 18px 44px rgba(4, 8, 20, .45); }
.shot img { display: block; width: 100%%; }
.studio { left: 130px; top: 20px; width: 1300px; height: 780px; border-radius: 18px; }
.chart { %(start)s: 24px; bottom: 34px; width: 560px; height: 376px; border-radius: 16px; }
.chart img { width: 1103px; max-width: none; position: absolute; left: %(crop)s; top: -84px; }
.short { %(end)s: 26px; bottom: 34px; width: 330px; height: 587px; border-radius: 30px; border: 7px solid #05070c; outline: 1px solid #4a5364; }
.short p { position: absolute; left: 0; right: 0; top: 63%%; text-align: center; color: #fff; font-size: 39px; font-weight: 900; line-height: 1.04; -webkit-text-stroke: 9px #0a0c14; paint-order: stroke fill; }
.short b { color: #ffe066; font-weight: 900; }
</style><body dir="%(dir)s"><div class="shot studio"><img src="%(studio)s"></div><div class="shot chart"><img src="%(dataviz)s"></div>
<div class="shot short"><img src="%(short)s"><p>%(caption)s</p></div>"""
CAPTION = {"en": "WON IT ON<br>THE <b>LAST</b> TURN", "he": "ניצחון<br>בסיבוב <b>האחרון</b>"}


def _data(path, kind):
    with open(path, "rb") as f:
        return f"data:image/{kind};base64," + base64.b64encode(f.read()).decode()


def _font(name):
    with open(os.path.join(ROOT, "assets", "fonts", name), "rb") as f:
        return base64.b64encode(f.read()).decode()


def main():
    parser = argparse.ArgumentParser(description="Make the picture at the top of the READMEs")
    parser.add_argument("--images", default=os.path.join(ROOT, "docs", "images"), help="The folder of the screenshots; the picture is saved there")
    images = parser.parse_args().images
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import demo_scenes
    from PIL import Image
    with tempfile.TemporaryDirectory() as tmp, demo_scenes.Painter("ffmpeg") as painter:
        short = os.path.join(tmp, "short.jpg")
        painter.picture(short, size="720x1280", seed=0)
        page = painter.browser.new_page(viewport=SIZE)
        for lang in ("en", "he"):
            folder = images if lang == "en" else os.path.join(images, "he")
            page.set_content(PAGE % {"latin": _font("heebo-latin.woff2"), "hebrew": _font("heebo-hebrew.woff2"), "dir": "rtl" if lang == "he" else "ltr",
                                     "start": "right" if lang == "he" else "left", "end": "left" if lang == "he" else "right",
                                     "studio": _data(os.path.join(folder, "studio.png"), "png"), "dataviz": _data(os.path.join(folder, "dataviz.png"), "png"),
                                     "short": _data(short, "jpeg"), "crop": "-293px" if lang == "he" else "-250px", "caption": CAPTION[lang]})
            page.evaluate("() => document.fonts.ready")
            out = os.path.join(folder, "hero.webp")
            Image.open(io.BytesIO(page.screenshot(omit_background=True))).save(out, quality=88, method=6)
            if os.path.getsize(out) > MAX_BYTES:
                raise RuntimeError(f"{out} is over {MAX_BYTES // 1024} KB")
            print(f"{out} - {os.path.getsize(out) // 1024} KB")


if __name__ == "__main__":
    main()
