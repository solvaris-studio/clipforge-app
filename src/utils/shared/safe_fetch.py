# utils/shared/safe_fetch.py
#
# 28.12.2026 (2.5): הורדה מכתובת שהמשתמש (או קובץ פרק שקיבל ממישהו) כתב. בלי הגבלה, כתובת כזו יכולה להפנות את השרת
# לשירותים פנימיים - נתב, NAS, שירות אחר על 127.0.0.1 - ישירות, דרך הפניה (redirect), או דרך שם מתחם שמצביע לשם.
# הבדיקה נעשית ברגע החיבור, על הכתובת שאליה באמת מתחברים: כך היא תופסת גם הפניות, וגם שם שהתשובה שלו משתנה בין
# בדיקה לחיבור (DNS rebinding).
# CLIPFORGE_ALLOW_PRIVATE_URLS=1 מתיר כתובות פנימיות, למי שהנתונים שלו יושבים על שרת בבית.
import http.client
import ipaddress
import os
import socket
import ssl
import urllib.parse
import urllib.request
from typing import Any, Dict, FrozenSet, Optional

ALLOW_PRIVATE_ENV = "CLIPFORGE_ALLOW_PRIVATE_URLS"


class BlockedAddress(OSError):
    """הכתובת מובילה לרשת הפנימית."""


def is_public_address(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        inner = ip.ipv4_mapped or ip.sixtofour
        if inner is None and ip in ipaddress.ip_network("64:ff9b::/96"):   # NAT64
            inner = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        if inner is not None:
            return is_public_address(str(inner))
    return ip.is_global and not ip.is_multicast


def private_allowed() -> bool:
    return os.environ.get(ALLOW_PRIVATE_ENV, "").strip().lower() in ("1", "true", "yes")


def _connector(proxy_hosts: FrozenSet[str]) -> Any:
    def create_connection(address: Any, timeout: Any = None, source_address: Any = None) -> socket.socket:
        host, port = address
        if private_allowed() or host.lower() in proxy_hosts:
            return socket.create_connection(address, timeout, source_address)
        last: Optional[OSError] = None
        for *_rest, sockaddr in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
            target = str(sockaddr[0])
            if not is_public_address(target):
                raise BlockedAddress("הכתובת מובילה לרשת הפנימית (המחשב הזה או הרשת הביתית), ולכן נחסמה. "
                                     f"כדי להתיר: משתנה הסביבה {ALLOW_PRIVATE_ENV}=1.")
            try:
                return socket.create_connection((target, port), timeout, source_address)
            except OSError as e:
                last = e
        raise last or OSError(f"אין כתובת ל-{host}")
    return create_connection


def _opener() -> urllib.request.OpenerDirector:
    # proxy שהוגדר במחשב (ארגון) יושב בדרך כלל ברשת הפנימית - החיבור אליו מותר, והוא זה שפונה החוצה
    proxies = urllib.request.getproxies()
    hosts = frozenset(h for h in ((urllib.parse.urlsplit(u if "://" in u else f"http://{u}").hostname or "") for u in proxies.values()) if h)
    connect = _connector(hosts)

    class Http(http.client.HTTPConnection):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self._create_connection = connect

    class Https(http.client.HTTPSConnection):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self._create_connection = connect

    class HttpHandler(urllib.request.HTTPHandler):
        def http_open(self, req: urllib.request.Request) -> Any:
            return self.do_open(Http, req)

    class HttpsHandler(urllib.request.HTTPSHandler):
        def https_open(self, req: urllib.request.Request) -> Any:
            return self.do_open(Https, req, context=ssl.create_default_context())

    # רשימה סגורה של handlers: בלי file:// ו-ftp:// גם אחרי הפניה
    director = urllib.request.OpenerDirector()
    for handler in (urllib.request.ProxyHandler(proxies), HttpHandler(), HttpsHandler(), urllib.request.HTTPDefaultErrorHandler(),
                    urllib.request.HTTPRedirectHandler(), urllib.request.HTTPErrorProcessor(), urllib.request.UnknownHandler()):
        director.add_handler(handler)
    return director


def open_url(url: str, headers: Optional[Dict[str, str]] = None, timeout: float = 30) -> Any:
    """כמו urlopen, רק לכתובות ציבוריות. נכשל עם URLError (OSError) שההסבר בתוכו."""
    return _opener().open(urllib.request.Request(url, headers=headers or {}), timeout=timeout)
