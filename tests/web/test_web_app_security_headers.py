"""28.12.2026 (2.5): כותרות ההגנה, בדיקת ה-Host, והמעבר לכתובת בלי הטוקן."""
import pytest
from fastapi.testclient import TestClient

from entrypoints import web_app, web_dashboard
from entrypoints.web import security_headers


@pytest.fixture
def client():
    web_app.limiter.reset()
    return TestClient(web_app.app, cookies={web_app._AUTH_COOKIE_NAME: web_app.ACCESS_TOKEN})


@pytest.fixture
def modes(monkeypatch):
    """trust_hosts כותב ל-web_app - monkeypatch מחזיר את הערכים בסוף."""
    monkeypatch.setattr(web_app, "TRUSTED_HOSTS", None)
    monkeypatch.setattr(web_app, "TRUST_IP_HOSTS", False)
    monkeypatch.delenv(security_headers.TRUSTED_HOSTS_ENV, raising=False)


@pytest.mark.parametrize("path", ["/", "/health", "/manifest.json", "/api/diagnostics-not-a-route", "/pair?code=x"])
def test_every_response_has_the_security_headers(client, path):
    headers = client.get(path).headers
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"


def test_an_unauthorized_response_has_them_too():
    response = TestClient(web_app.app).get("/")
    assert response.status_code == 401
    assert response.headers["x-frame-options"] == "DENY"


def test_a_route_keeps_its_own_stricter_header(client):
    assert client.get("/pair?code=x").headers["referrer-policy"] == "no-referrer"


def test_the_policy_allows_no_outside_source():
    for directive in security_headers.CONTENT_SECURITY_POLICY.split("; "):
        for source in directive.split()[1:]:
            assert source in {"'self'", "'none'", "'unsafe-inline'", "data:", "blob:"}, directive
    assert "script-src 'self' 'unsafe-inline';" in security_headers.CONTENT_SECURITY_POLICY   # בלי data:/blob: לסקריפטים


def test_the_generated_api_pages_are_off(client):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


# ---------- הכתובת בלי הטוקן ----------
def test_the_token_link_moves_to_a_clean_address_and_keeps_the_other_parameters():
    client = TestClient(web_app.app, follow_redirects=False)
    response = client.get(f"/?import_profile=z.a%2Bb&token={web_app.ACCESS_TOKEN}&screen=phone")
    assert response.status_code == 303
    assert response.headers["location"] == "/?import_profile=z.a%2Bb&screen=phone"
    assert response.headers["cache-control"] == "no-store"
    assert "HttpOnly" in response.headers["set-cookie"]
    assert client.get("/").status_code == 200


def test_the_token_in_an_api_call_is_not_redirected():
    client = TestClient(web_app.app, follow_redirects=False)
    assert client.get(f"/api/access_token?token={web_app.ACCESS_TOKEN}").status_code == 200


def test_a_wrong_token_in_the_link_is_still_refused():
    assert TestClient(web_app.app, follow_redirects=False).get("/?token=wrong").status_code == 401


# ---------- Host ----------
def _status(client, host):
    return client.get("/health", headers={"host": host}).status_code


def test_the_normal_mode_answers_only_as_this_computer(client, modes):
    web_app.trust_hosts()
    for host in ("127.0.0.1:8878", "localhost:8878", "[::1]:8878", "LOCALHOST"):
        assert _status(client, host) == 200, host
    for host in ("evil.example:8878", "10.0.0.29:8878", "127.0.0.1.evil.example", ""):
        assert _status(client, host) == 421, host


def test_lan_mode_accepts_addresses_and_the_computer_name_but_no_other_name(client, modes, monkeypatch):
    monkeypatch.setattr("socket.gethostname", lambda: "GAMING-PC")
    web_app.trust_hosts(lan=True)
    for host in ("192.168.1.20:8878", "[fe80::1]:8878", "gaming-pc:8878", "gaming-pc.local:8878"):
        assert _status(client, host) == 200, host
    assert _status(client, "evil.example:8878") == 421


def test_the_user_can_add_a_name(client, modes, monkeypatch):
    monkeypatch.setenv(security_headers.TRUSTED_HOSTS_ENV, "clips.example.net, Other.example:443")
    web_app.trust_hosts()
    assert _status(client, "clips.example.net") == 200
    assert _status(client, "other.example:443") == 200
    assert _status(client, "evil.example") == 421


def test_a_foreign_host_cannot_open_the_log_socket(client, modes):
    from starlette.websockets import WebSocketDisconnect
    web_app.trust_hosts()
    with client.websocket_connect("/ws", headers={"host": "127.0.0.1:8878"}) as ws:
        assert ws is not None      # אותו לקוח, מהמחשב עצמו: מתחבר (סירוב זורק כבר כאן)
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws", headers={"host": "evil.example"}) as ws:
            ws.receive_text()


def test_the_status_page_has_the_same_protection(monkeypatch):
    monkeypatch.setattr(web_dashboard, "TRUSTED_HOSTS", {"127.0.0.1", "localhost", "::1"})
    client = TestClient(web_dashboard.app)
    assert client.get("/api/status", headers={"host": "evil.example"}).status_code == 421
    good = client.get("/api/status", headers={"host": "127.0.0.1:8877"})
    assert good.status_code == 200 and good.headers["x-frame-options"] == "DENY"


# ---------- המפתחות ב-.env ----------
def test_moving_the_env_keys_from_the_browser(client, tmp_path, monkeypatch):
    from utils.shared import credential_rotation, secrets_vault
    from tests.infra.test_secrets_vault import _FakeKeyring
    env = tmp_path / ".env"
    env.write_text("GEMINI_API_KEY=g-123\nSTEAM_ID=7\n", encoding="utf-8")
    monkeypatch.setattr(secrets_vault, "keyring", _FakeKeyring())
    monkeypatch.setattr(secrets_vault, "default_env_path", lambda: str(env))
    monkeypatch.setattr(credential_rotation, "ROTATION_LOG_PATH", str(tmp_path / "rotation.json"))
    assert client.get("/api/credentials/plain").json() == {"names": ["GEMINI_API_KEY"], "available": True}
    assert client.post("/api/credentials/protect", headers={"origin": "http://evil.example"}).status_code == 403
    assert client.post("/api/credentials/protect").json() == {"ok": True, "moved": ["GEMINI_API_KEY"], "different": []}
    assert client.get("/api/credentials/plain").json()["names"] == []
    assert "g-123" not in env.read_text(encoding="utf-8")
