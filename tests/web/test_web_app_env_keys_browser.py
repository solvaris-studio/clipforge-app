"""28.12.2026 (2.5): ההצעה להעביר מפתחות מ-.env באבחון המערכת - מוצגת רק כשיש מה, ופועלת רק אחרי אישור."""
import pytest

pytestmark = pytest.mark.browser


def test_the_notice_moves_the_keys_only_after_confirming(editor_page, tmp_path, monkeypatch):
    from tests.infra.test_secrets_vault import _FakeKeyring
    from utils.shared import credential_rotation, secrets_vault
    env = tmp_path / ".env"
    env.write_text("GEMINI_API_KEY=g-123\n", encoding="utf-8")
    monkeypatch.setattr(secrets_vault, "keyring", _FakeKeyring())
    monkeypatch.setattr(secrets_vault, "default_env_path", lambda: str(env))
    monkeypatch.setattr(credential_rotation, "ROTATION_LOG_PATH", str(tmp_path / "rotation.json"))
    page = editor_page
    page.evaluate("() => { openDiagnostics(); }")
    page.wait_for_selector("#credentialPlainNotice button")
    assert "GEMINI_API_KEY" in page.inner_text("#credentialPlainNotice")
    page.click("#credentialPlainNotice button")
    page.wait_for_selector("#veConfirmModalBg.show")
    page.click("#veConfirmCancelBtn")
    assert "g-123" in env.read_text(encoding="utf-8")
    page.click("#credentialPlainNotice button")
    page.wait_for_selector("#veConfirmModalBg.show")
    page.click("#veConfirmOkBtn")
    page.wait_for_function("() => document.getElementById('credentialPlainNotice').hidden")
    assert "g-123" not in env.read_text(encoding="utf-8")
