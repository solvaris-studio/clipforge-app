# entrypoints/web/security_headers.py
#
# 28.12.2026 (2.5): מה שהדפדפן אוכף על הדפים שלנו, ובדיקת ה-Host. משמש את web_app.py ואת web_dashboard.py.
# - Content-Security-Policy: הדף טוען רק מהשרת עצמו. ה-HTML משתמש ב-onclick ובסגנונות בתוך הדף, ולכן 'unsafe-inline'
#   נשאר; מה שנחסם הוא כל מקור חיצוני (סקריפט, תמונה, שליחת נתונים), הטמעה באתר אחר, <base> ו-<object>.
# - בדיקת Host: אתר זר ששם המתחם שלו מצביע על 127.0.0.1 (DNS rebinding) מגיע עם השם שלו ב-Host, ונדחה. כתובת IP אי אפשר
#   לזייף ככה, ולכן במצב --lan כל כתובת IP מתקבלת.
# - CLIPFORGE_TRUSTED_HOSTS: שמות נוספים (מופרדים בפסיק) למי שהקים מנהרה או שם מתחם משלו.
import ipaddress
import os
from typing import Collection, MutableMapping, Optional, Set

TRUSTED_HOSTS_ENV = "CLIPFORGE_TRUSTED_HOSTS"

CONTENT_SECURITY_POLICY = "; ".join((
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "media-src 'self' data: blob:",
    "font-src 'self' data:",
    "connect-src 'self' data: blob:",
    "worker-src 'self' blob:",
    "object-src 'none'",
    "frame-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
))

HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), geolocation=(), payment=(), usb=(), microphone=(self)",
}


def apply_headers(headers: MutableMapping[str, str]) -> None:
    """מוסיף את הכותרות החסרות. route שקבע כותרת משלו (למשל /pair עם no-referrer) נשאר איתה."""
    for name, value in HEADERS.items():
        headers.setdefault(name, value)


def host_name(host_and_port: str) -> str:
    """'100.1.2.3:8878' -> '100.1.2.3', '[::1]:8878' -> '::1', 'Pc.Tail.ts.net.' -> 'pc.tail.ts.net'."""
    host = host_and_port.strip().lower()
    if host.startswith("["):
        return host[1:].split("]", 1)[0]
    return (host.rsplit(":", 1)[0] if host.count(":") == 1 else host).rstrip(".")


def extra_hosts() -> Set[str]:
    return {host_name(name) for name in os.environ.get(TRUSTED_HOSTS_ENV, "").split(",") if name.strip()}


def is_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host.split("%", 1)[0])
        return True
    except ValueError:
        return False


def host_allowed(host_header: str, trusted: Optional[Collection[str]], allow_ip: bool = False) -> bool:
    """trusted=None: אין בדיקה (המודול יובא בלי להפעיל שרת - טסטים וכלי פיתוח)."""
    if trusted is None:
        return True
    host = host_name(host_header)
    return host in trusted or (allow_ip and is_ip(host))
