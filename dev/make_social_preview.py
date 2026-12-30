"""The picture GitHub shows when a link to the repository is shared: docs/images/social-preview.png, 1280x640.

The name and one line on the left, and the picture of dev/make_hero.py on the right. The colors and the font are the
app's (styles/00-tokens.css, Heebo). No network and no user data. Run it after dev/make_hero.py. GitHub has no API for
this picture: upload it by hand in Settings, General, Social preview.

    uv run python dev/make_social_preview.py
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "images", "social-preview.png")
SIZE = (1280, 640)
BG = "#0e2a33"
TEXT, MUTED = "#ffffff", "#b5d0d6"
FONT = os.path.join(ROOT, "assets", "fonts", "heebo-latin.woff2")
ICON = os.path.join(ROOT, "assets", "app_icon.png")
HERO = os.path.join(ROOT, "docs", "images", "hero.webp")
TAGLINE = ("Clips and data videos,", "edited on your own PC")
FOOTER = "Free and open source, for Windows"


def _font(size, weight):
    font = ImageFont.truetype(FONT, size)
    font.set_variation_by_axes([weight])
    return font


def render():
    img = Image.new("RGB", SIZE, BG)
    hero = Image.open(HERO).convert("RGBA").resize((1140, 670), Image.LANCZOS)
    img.paste(hero, (560, -14), hero)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, 548, SIZE[1]), fill=BG)
    icon = Image.open(ICON).convert("RGBA").resize((104, 104), Image.LANCZOS)
    img.paste(icon, (64, 104), icon)
    draw.text((64, 226), "ClipForge", font=_font(94, 800), fill=TEXT)
    for i, line in enumerate(TAGLINE):
        draw.text((64, 350 + i * 50), line, font=_font(39, 500), fill=TEXT)
    draw.text((64, 484), FOOTER, font=_font(26, 400), fill=MUTED)
    return img


def main():
    img = render()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    img.save(OUT, optimize=True)
    print(f"{OUT} - {img.size[0]}x{img.size[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
