# tests/infra/test_secrets_vault.py
#
# utils/shared/secrets_vault.py - שכבת Windows Credential Manager (keyring) עם fallback
# ל-.env. keyring עצמו ממופתח לגמרי (לא נוגע ב-Credential Manager האמיתי של
# המחשב בטסטים). מכסה גם את הקישור ל-item: מעקב "גיל מפתח" - set_secret
# אמור לרשום סבב בכל קריאה מוצלחת.


import pytest

from utils.shared import secrets_vault


class _FakeKeyring:
    def __init__(self):
        self.store = {}

    def get_password(self, service, key):
        return self.store.get((service, key))

    def set_password(self, service, key, value):
        self.store[(service, key)] = value

    def delete_password(self, service, key):
        del self.store[(service, key)]


@pytest.fixture(autouse=True)
def _isolate_rotation_path(tmp_path, monkeypatch):
    from utils.shared import credential_rotation as cr
    monkeypatch.setattr(cr, "ROTATION_LOG_PATH", str(tmp_path / "credential_rotation.json"))


def test_get_secret_prefers_keyring_over_env(monkeypatch):
    fake = _FakeKeyring()
    fake.store[(secrets_vault.SERVICE_NAME, "GEMINI_API_KEY")] = "from-vault"
    monkeypatch.setattr(secrets_vault, "keyring", fake)
    monkeypatch.setenv("GEMINI_API_KEY", "from-env")
    assert secrets_vault.get_secret("GEMINI_API_KEY") == "from-vault"


def test_get_secret_falls_back_to_env_when_not_in_vault(monkeypatch):
    monkeypatch.setattr(secrets_vault, "keyring", _FakeKeyring())
    monkeypatch.setenv("GEMINI_API_KEY", "from-env")
    assert secrets_vault.get_secret("GEMINI_API_KEY") == "from-env"


def test_get_secret_falls_back_to_env_when_keyring_unavailable(monkeypatch):
    monkeypatch.setattr(secrets_vault, "keyring", None)
    monkeypatch.setenv("GEMINI_API_KEY", "from-env")
    assert secrets_vault.get_secret("GEMINI_API_KEY") == "from-env"


def test_get_secret_returns_default_when_nowhere_found(monkeypatch):
    monkeypatch.setattr(secrets_vault, "keyring", _FakeKeyring())
    monkeypatch.delenv("SOME_UNSET_KEY", raising=False)
    assert secrets_vault.get_secret("SOME_UNSET_KEY", default="fallback") == "fallback"


def test_set_secret_writes_to_keyring(monkeypatch):
    fake = _FakeKeyring()
    monkeypatch.setattr(secrets_vault, "keyring", fake)
    secrets_vault.set_secret("GEMINI_API_KEY", "new-value")
    assert fake.store[(secrets_vault.SERVICE_NAME, "GEMINI_API_KEY")] == "new-value"


def test_set_secret_raises_when_keyring_unavailable(monkeypatch):
    monkeypatch.setattr(secrets_vault, "keyring", None)
    with pytest.raises(RuntimeError):
        secrets_vault.set_secret("GEMINI_API_KEY", "new-value")


def test_set_secret_records_rotation_timestamp(monkeypatch):
    from utils.shared import credential_rotation as cr
    monkeypatch.setattr(secrets_vault, "keyring", _FakeKeyring())
    assert cr.get_rotation_date("GEMINI_API_KEY") is None
    secrets_vault.set_secret("GEMINI_API_KEY", "new-value")
    assert cr.get_rotation_date("GEMINI_API_KEY") is not None
    assert cr.get_age_days("GEMINI_API_KEY") == 0


def test_delete_secret_removes_from_keyring(monkeypatch):
    fake = _FakeKeyring()
    fake.store[(secrets_vault.SERVICE_NAME, "GEMINI_API_KEY")] = "value"
    monkeypatch.setattr(secrets_vault, "keyring", fake)
    secrets_vault.delete_secret("GEMINI_API_KEY")
    assert (secrets_vault.SERVICE_NAME, "GEMINI_API_KEY") not in fake.store


def test_delete_secret_is_a_no_op_without_keyring(monkeypatch):
    monkeypatch.setattr(secrets_vault, "keyring", None)
    secrets_vault.delete_secret("GEMINI_API_KEY")  # לא אמור לזרוק


def test_delete_secret_swallows_missing_key_error(monkeypatch):
    monkeypatch.setattr(secrets_vault, "keyring", _FakeKeyring())
    secrets_vault.delete_secret("NEVER_SET_KEY")  # לא אמור לזרוק KeyError


def test_is_vault_available_reflects_keyring_presence(monkeypatch):
    monkeypatch.setattr(secrets_vault, "keyring", _FakeKeyring())
    assert secrets_vault.is_vault_available() is True
    monkeypatch.setattr(secrets_vault, "keyring", None)
    assert secrets_vault.is_vault_available() is False


# ---------- 28.12.2026 (2.5): העברה מ-.env ודרך חזרה ----------
ENV = "# my keys\nGEMINI_API_KEY=g-123\nSTEAM_ID=7656\nDISCORD_TOKEN='d.45#6'\n\nTWITCH_CLIENT_ID=\n"


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    fake = _FakeKeyring()
    monkeypatch.setattr(secrets_vault, "keyring", fake)
    path = tmp_path / ".env"
    path.write_text(ENV, encoding="utf-8")
    return path, fake.store


def test_moving_env_secrets_empties_only_the_secret_lines(env_file):
    path, store = env_file
    assert secrets_vault.plain_secrets(str(path)) == ["GEMINI_API_KEY", "DISCORD_TOKEN"]
    assert secrets_vault.move_env_secrets(str(path)) == {"moved": ["GEMINI_API_KEY", "DISCORD_TOKEN"], "different": []}
    assert store == {(secrets_vault.SERVICE_NAME, "GEMINI_API_KEY"): "g-123", (secrets_vault.SERVICE_NAME, "DISCORD_TOKEN"): "d.45#6"}
    text = path.read_text(encoding="utf-8")
    assert "g-123" not in text and "d.45" not in text
    assert "# my keys" in text and "STEAM_ID=7656" in text
    assert secrets_vault.plain_secrets(str(path)) == []
    assert [p.name for p in path.parent.iterdir() if p.name.startswith(".env")] == [".env"]


def test_a_different_value_in_the_vault_is_reported_and_nothing_is_lost(env_file):
    path, store = env_file
    store[(secrets_vault.SERVICE_NAME, "GEMINI_API_KEY")] = "newer"
    assert secrets_vault.move_env_secrets(str(path)) == {"moved": ["DISCORD_TOKEN"], "different": ["GEMINI_API_KEY"]}
    assert store[(secrets_vault.SERVICE_NAME, "GEMINI_API_KEY")] == "newer" and "g-123" in path.read_text(encoding="utf-8")


def test_a_value_the_vault_did_not_keep_stays_in_the_file(env_file, monkeypatch):
    path, _store = env_file
    monkeypatch.setattr(secrets_vault.keyring, "set_password", lambda *a: None)
    assert secrets_vault.move_env_secrets(str(path))["moved"] == []
    assert path.read_text(encoding="utf-8") == ENV


def test_the_way_back_writes_the_same_values(env_file):
    from dotenv import dotenv_values
    path, _store = env_file
    before = dotenv_values(str(path))
    secrets_vault.move_env_secrets(str(path))
    assert secrets_vault.restore_env_secrets(str(path)) == ["GEMINI_API_KEY", "DISCORD_TOKEN"]
    assert dotenv_values(str(path)) == before
