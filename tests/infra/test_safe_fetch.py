"""28.12.2026 (2.5): הורדה מכתובת לא מגיעה לרשת הפנימית - ישירות, דרך הפניה או דרך שם מתחם."""
import http.server
import socket
import threading

import pytest
from hypothesis import given, strategies as st

from utils.shared import safe_fetch


@pytest.mark.parametrize("address", [
    "127.0.0.1", "10.0.0.138", "192.168.1.1", "172.16.5.5", "169.254.169.254", "100.100.1.1", "0.0.0.0", "224.0.0.1", "::1", "::",
    "fe80::1%12", "fd00::5", "::ffff:127.0.0.1", "::ffff:192.168.1.1", "64:ff9b::7f00:1", "2002:7f00:1::", "not-an-address", ""])
def test_internal_addresses_are_not_public(address):
    assert not safe_fetch.is_public_address(address)


@pytest.mark.parametrize("address", ["8.8.8.8", "2606:4700:4700::1111", "::ffff:8.8.8.8"])
def test_internet_addresses_are_public(address):
    assert safe_fetch.is_public_address(address)


@given(st.text(max_size=40))
def test_any_text_gets_an_answer_and_not_a_crash(text):
    assert safe_fetch.is_public_address(text) in (True, False)


@pytest.fixture
def server():
    """שרת מקומי: / עונה "data", /to-file מפנה ל-file://."""
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/to-file":
                self.send_response(302)
                self.send_header("Location", "file:///C:/Windows/win.ini")
                self.end_headers()
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"data")

        def log_message(self, *args):
            pass

    httpd = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(autouse=True)
def direct(monkeypatch):
    monkeypatch.setattr("urllib.request.getproxies", lambda: {})
    monkeypatch.delenv(safe_fetch.ALLOW_PRIVATE_ENV, raising=False)


def test_this_computer_is_blocked_with_an_explanation(server):
    for host in ("127.0.0.1", "localhost"):
        with pytest.raises(OSError, match="CLIPFORGE_ALLOW_PRIVATE_URLS"):
            safe_fetch.open_url(f"http://{host}:{server}/")


def test_a_name_that_points_inside_is_blocked(server, monkeypatch):
    real = socket.getaddrinfo
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **k: real("127.0.0.1" if host == "data.example" else host, *a, **k))
    with pytest.raises(OSError, match="CLIPFORGE_ALLOW_PRIVATE_URLS"):
        safe_fetch.open_url(f"http://data.example:{server}/")


def test_a_redirect_to_the_inside_is_blocked(server, monkeypatch):
    """הקפיצה הראשונה ציבורית (מדומה), השנייה ל-127.0.0.1."""
    real = safe_fetch.is_public_address
    calls = []

    def first_hop_is_public(address):
        calls.append(address)
        return True if len(calls) == 1 else real(address)

    monkeypatch.setattr(safe_fetch, "is_public_address", first_hop_is_public)

    class Redirect(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{server}/")
            self.end_headers()

        def log_message(self, *args):
            pass

    httpd = http.server.HTTPServer(("127.0.0.1", 0), Redirect)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        with pytest.raises(OSError, match="CLIPFORGE_ALLOW_PRIVATE_URLS"):
            safe_fetch.open_url(f"http://127.0.0.1:{httpd.server_address[1]}/")
        assert len(calls) == 2
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_the_user_can_allow_it_but_a_redirect_to_a_file_still_fails(server, monkeypatch):
    monkeypatch.setenv(safe_fetch.ALLOW_PRIVATE_ENV, "1")
    with safe_fetch.open_url(f"http://127.0.0.1:{server}/") as response:
        assert response.read() == b"data"
    with pytest.raises(OSError):
        safe_fetch.open_url(f"http://127.0.0.1:{server}/to-file")
