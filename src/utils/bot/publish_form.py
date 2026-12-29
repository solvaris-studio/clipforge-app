# utils/bot/publish_form.py
#
# 28.12.2026 (2.5): טופס פרסום אחד - אותם כותרת, תיאור ותגיות לכל הפלטפורמות. כאן: הטקסט הסופי של כל פלטפורמה וכמה הוא
# תופס מהמגבלה שלה. המונה במסך וההעלאה עצמה עוברים דרך אותן פונקציות, אז מה שרואים הוא מה שנשלח.
# יוטיוב סופר בתיאור בתים (אות עברית = 2), השאר סופרים יחידות UTF-16 (upload_package.units).
from typing import Any, Dict, List

from utils.bot import platforms, upload_package, youtube_extras

DISCORD_LIMIT = 1900          # discord_outbox חותך ב-1900, כדי שיישאר מקום מתחת ל-2,000 של דיסקורד
YOUTUBE_TAGS_LIMIT = 500      # כל התגיות יחד, כולל הפסיקים (ותגית עם רווח נספרת עם מירכאות)
MAX_TAGS = 30
_UNLIMITED = 10 ** 9


def tag_list(value: Any) -> List[str]:
    """תגיות מהשדה: רשימה, או טקסט מופרד בפסיקים, שורות או רווחים. בלי # ובלי כפילויות."""
    if isinstance(value, str):
        value = value.replace(",", " ").split()
    if not isinstance(value, list):
        return []
    out: Dict[str, str] = {}
    for tag in value:
        clean = str(tag).strip().lstrip("#").strip()
        if clean:
            out.setdefault(clean.casefold(), clean)
    return list(out.values())[:MAX_TAGS]


def youtube_fields(title: str, description: str, tags: List[str]) -> Dict[str, Any]:
    """{"title", "description", "tags"} כמו שיוטיוב מקבל. הקיצור של התיאור (עם הפרקים ו-#Shorts) ב-youtube_extras.with_extras."""
    plain = " ".join(str(title or "").replace("<", "").replace(">", "").split())
    kept: List[str] = []
    used = 0
    for tag in tags:
        tag = tag.replace("<", "").replace(">", "")
        size = len(tag) + (2 if " " in tag else 0) + (1 if kept else 0)
        if tag and used + size <= YOUTUBE_TAGS_LIMIT:
            kept.append(tag)
            used += size
    body = "\n\n".join(part for part in (str(description or "").strip(), upload_package.hashtags(tags)) if part)
    return {"title": upload_package.shorten(plain, platforms.PLATFORMS["youtube"].title_limit, ""), "description": body, "tags": kept}


def discord_message(title: str, description: str, tags: List[str]) -> str:
    return upload_package.caption(platforms.PLATFORMS["discord"]._replace(caption_limit=DISCORD_LIMIT), title, description, tags)["caption"]


def usage(platform: platforms.Platform, title: str, description: str, tags: List[str], extras: str = "") -> Dict[str, Any]:
    """כמה הטקסט המלא תופס, לפני קיצור: {"used", "limit", "title_used", "title_limit", "bytes"}. used מעל limit = יקוצר.
    extras - מה שנוסף לבד בסוף התיאור של יוטיוב (פרקים ו-#Shorts), ותופס גם הוא מקום."""
    plain = " ".join(str(title or "").split())
    title_used = upload_package.units(plain) if platform.title_limit else 0
    if platform.how == "api":
        body = youtube_fields(title, description, tags)["description"]
        used = len("\n\n".join(part for part in (body, extras) if part).encode("utf-8"))
        limit = youtube_extras.MAX_DESCRIPTION_BYTES
    else:
        full = platform._replace(caption_limit=_UNLIMITED, title_limit=_UNLIMITED if platform.title_limit else 0)
        used = upload_package.units(upload_package.caption(full, title, description, tags)["caption"])
        limit = DISCORD_LIMIT if platform.how == "bot" else platform.caption_limit
    return {"used": used, "limit": limit, "title_used": title_used, "title_limit": platform.title_limit, "bytes": platform.how == "api"}
