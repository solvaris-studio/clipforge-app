# tests/web/test_web_app_daily_backup_browser.py
#
# 28.12.2026 (2.5): הגיבוי היומי בחלון ההגדרות - גיבוי עכשיו, אזהרת אותו כונן, בחירת תיקייה ושחזור, על data/ הזמנית של הטסטים.
import json
import os

import pytest

from utils.shared import auto_backup, data_paths

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


@pytest.fixture
def data(tmp_path, monkeypatch, editor_server):
    folder = tmp_path / "data"
    folder.mkdir()
    (folder / "config.json").write_text('{"v": 1}', encoding="utf-8")
    monkeypatch.setattr(editor_server["web_app"], "DATA_DIR", str(folder))
    return folder


def test_back_up_choose_a_folder_and_restore(editor_page, data, tmp_path):
    page = editor_page
    page.evaluate("() => { closeVeEditor(); openSettingsModal(); }")
    page.wait_for_selector("#dailyBackupNow")
    assert "עוד לא נוצר גיבוי" in page.inner_text("#dailyBackupLast")
    assert page.is_visible("#dailyBackupSameDrive")
    page.click("#dailyBackupNow")
    page.wait_for_selector("#dailyBackupList .backup-row")
    assert "הגיבוי האחרון" in page.inner_text("#dailyBackupLast")

    (data / "config.json").write_text('{"v": 2}', encoding="utf-8")
    page.click("#dailyBackupList .backup-row button")
    page.wait_for_selector("#veConfirmModalBg.show")
    with page.expect_response("**/api/backup/daily/restore") as restored:
        page.click("#veConfirmOkBtn")
    assert restored.value.ok
    page.wait_for_function("() => document.getElementById('veConfirmModalBg').innerText.includes('פתח אותו שוב')")
    page.click("#veConfirmOkBtn")
    page.wait_for_function("() => document.querySelectorAll('#dailyBackupList .backup-row').length === 2")
    assert json.loads((data / "config.json").read_text(encoding="utf-8")) == {"v": 1}

    other = tmp_path / "other"
    other.mkdir()
    page.click("#dailyBackup .backup-row >> text=בחר תיקייה")
    page.wait_for_selector("#modalBg.show")
    page.evaluate("(p) => { state.browsePath = p; chooseCurrentFolder(); }", str(other))
    page.wait_for_function("(p) => document.getElementById('dailyBackupFolder').textContent === p", arg=str(other))
    assert auto_backup.load_settings(str(data)) == {"enabled": True, "folder": str(other)}
    page.uncheck("#dailyBackupEnabled")
    page.wait_for_function("() => !document.getElementById('dailyBackupNow').disabled")
    assert os.path.exists(data / data_paths.BACKUP_SETTINGS)


def test_the_folder_picker_opens_above_the_settings_window(editor_page, data):
    page = editor_page
    page.evaluate("() => { closeVeEditor(); openSettingsModal(); }")
    page.click("#dailyBackup .backup-row >> text=בחר תיקייה")
    page.wait_for_selector("#modalBg.show")
    top = page.evaluate("""() => { const r = document.querySelector('#modalBg .modal').getBoundingClientRect();
      return !!document.elementFromPoint(r.left + r.width / 2, r.top + 20).closest('#modalBg'); }""")
    assert top is True
