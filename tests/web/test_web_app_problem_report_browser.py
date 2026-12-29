# tests/web/test_web_app_problem_report_browser.py
#
# 28.12.2026 (2.5): דוח תקלה מתוך "אבחון מערכת" - מוצג, ניתן לעריכה, ונשמר לקובץ רק בלחיצה.
import pytest

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")


def test_the_report_is_shown_and_saved_with_the_users_edits(editor_page, editor_server, monkeypatch):
    from entrypoints.web.routes import system
    monkeypatch.setattr(system.problem_report, "build", lambda: "===== System =====\nClipForge\nremove me\n")
    page = editor_page
    page.evaluate("() => { closeVeEditor(); openDiagnostics(); }")
    page.click("text=צור דוח תקלה")
    page.wait_for_selector("#problemReportText")
    assert "ClipForge" in page.input_value("#problemReportText")
    assert page.get_attribute("#problemReportBox a", "href").startswith("https://github.com/solvaris-studio/clipforge-app/issues/new")
    page.fill("#problemReportText", "===== System =====\nClipForge\n")
    with page.expect_download() as download:
        page.click("#problemReportSave")
    assert download.value.suggested_filename.startswith("clipforge_report_")
    with open(download.value.path(), encoding="utf-8") as f:
        assert f.read() == "===== System =====\nClipForge\n"
