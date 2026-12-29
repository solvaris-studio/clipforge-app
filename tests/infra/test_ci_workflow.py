# tests/infra/test_ci_workflow.py
#
# סבב ייצוב (16.10.2026): ה-CI עולה כסף (ריפו פרטי, windows-latest נספר פי 2) - ולכן יש בו מסנן paths,
# concurrency ותקרת זמן. הטסט שומר שהחיסכון לא יאכל כיסוי: כל שינוי בקוד מריץ את ה-CI, push של
# תיעוד בלבד לא, ושני קובצי התיעוד שטסטים קוראים (README.md, docs/video_editor.md) כן.
# 21.10.2026 (מכסה חינמית): lint על ubuntu, ושלושת ה-jobs של Windows ב-PR וידנית - כל קוד נבדק במלואו ב-PR שלו.
import os
from tests import PROJECT_ROOT
import re
import shutil
import subprocess

import yaml

from dev import ci_changes

ROOT = PROJECT_ROOT
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "ci.yml")


def _workflow():
    with open(WORKFLOW, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _glob(pattern):
    """תבנית של מסנן paths ב-GitHub: ** = כל תו (גם /), * = כל תו חוץ מ-/."""
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out + r"\Z")


def _triggers(files, patterns):
    """כמו GitHub: לכל קובץ התבנית האחרונה שמתאימה קובעת; ריצה אם לפחות קובץ אחד בפנים."""
    rules = [(not p.startswith("!"), _glob(p.lstrip("!"))) for p in patterns]
    for path in files:
        included = False
        for positive, rx in rules:
            if rx.match(path):
                included = positive
        if included:
            return True
    return False


def test_every_job_has_a_time_limit_and_only_lint_leaves_windows():
    jobs = _workflow()["jobs"]
    assert set(jobs) == {"changes", "lint", "unit", "browser", "ci-ok"}
    for name, job in jobs.items():
        assert job["runs-on"] == ("windows-latest" if name in ("unit", "browser") else "ubuntu-latest"), name
        assert 10 <= job["timeout-minutes"] <= 60, name
    # mypy בלינוקס בודק כמו ב-Windows (בלי --platform: subprocess.CREATE_NO_WINDOW לא קיים)
    commands = [step.get("run", "") for step in jobs["lint"]["steps"]]
    assert "uv run mypy --platform win32" in commands


def test_windows_jobs_run_on_pull_requests_and_by_hand_but_not_on_push():
    # 21.10.2026 (מכסה חינמית): push ל-master = קוד שכבר עבר את ה-PR שלו; שם רק lint הזול
    workflow = _workflow()
    on = workflow[True]
    assert set(on["pull_request"]["branches"]) == {"main", "master"}
    for name in ("unit", "browser"):
        job = workflow["jobs"][name]
        # 30.10.2026: בריפו הציבורי (runner בלי חיוב) unit רץ גם על push ל-main; browser נשאר ל-PR ולהרצה ידנית
        expected = "github.event_name != 'push'" + (" || github.event.repository.private == false" if name == "unit" else "")
        assert job["if"] == expected, name
        assert job["needs"] == "lint", name
    # 28.12.2026: lint לא רץ בתיעוד בלבד, וכל מי שמחכה לו מדלג איתו
    assert workflow["jobs"]["lint"]["if"] == "needs.changes.outputs.code == 'true'" and workflow["jobs"]["lint"]["needs"] == "changes"


def test_a_newer_push_cancels_the_older_run_on_the_same_ref():
    concurrency = _workflow()["concurrency"]
    assert "${{ github.ref }}" in concurrency["group"] and concurrency["cancel-in-progress"] is True


def test_code_changes_always_run_and_docs_only_changes_do_not():
    on = _workflow()[True]  # YAML 1.1: המפתח on נקרא כ-True
    assert "workflow_dispatch" in on
    patterns = on["push"]["paths"]
    assert "paths-ignore" not in on["push"]
    # כל קובץ בגיט שאינו תיעוד מריץ את ה-CI
    listed = subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True, text=True, encoding="utf-8", check=True)
    tracked = [line for line in listed.stdout.splitlines() if line]
    code = [path for path in tracked if not path.endswith(".md") and not path.startswith("docs/")]
    assert len(code) > 500
    missed = [path for path in code if not _triggers([path], patterns)]
    assert missed == []
    # תיעוד בלבד - לא; חוץ ממה שטסטים קוראים
    assert not _triggers(["AGENTS.md"], patterns)
    assert not _triggers(["docs/history/ROADMAP_2026-10-10.md", "docs/dataviz.md", "docs/web_ui.md"], patterns)
    assert _triggers(["README.md"], patterns) and _triggers(["docs/video_editor.md"], patterns) and _triggers(["docs/readme/README.es.md"], patterns)
    assert _triggers(["AGENTS.md", "src/utils/shared/db.py"], patterns)
    # 28.12.2026: ב-PR ההחלטה עצמה עברה ל-dev/ci_changes.py, עם אותם כללים בדיוק
    for path in tracked:
        assert ci_changes.needs_ci([path]) == _triggers([path], patterns), path
    assert ci_changes.needs_ci([]) and ci_changes.needs_ci(["AGENTS.md\n", "src/a.py\n"]) and not ci_changes.needs_ci(["AGENTS.md\n", "docs/x.png"])


def test_a_pull_request_always_gets_the_summary_check():
    """בדיקת חובה חייבת לרוץ בכל PR: בלי מסנן paths, ועם job שרץ תמיד ונכשל כשמשהו נכשל או בוטל."""
    workflow = _workflow()
    assert set(workflow[True]["pull_request"]) == {"branches"}
    jobs = workflow["jobs"]
    summary = jobs["ci-ok"]
    assert summary["if"] == "always()" and set(summary["needs"]) == set(jobs) - {"ci-ok"}
    script = summary["steps"][0]["run"]
    bash = shutil.which("bash")
    if bash is None:
        return
    for results, changes, ok in (("success success success success success", "success", True), ("success skipped skipped skipped skipped", "success", True),
                                 ("success success failure success success", "success", False), ("success cancelled skipped skipped skipped", "success", False),
                                 ("failure skipped skipped skipped skipped", "failure", False), ("skipped skipped skipped skipped skipped", "skipped", False)):
        done = subprocess.run([bash, "-c", script], env={**os.environ, "RESULTS": results, "CHANGES": changes}, capture_output=True)
        assert (done.returncode == 0) is ok, results


# 28.12.2026: לפגיעות של Pillow ב-ImageMath אין עדיין גרסה מתוקנת, והיא הפילה את ה-CI לפני שהטסטים רצו. חריגה אחת, מוגדרת בשם
AUDIT = "uv run pip-audit --ignore-vuln CVE-2026-137940"


def test_the_dependency_scan_ignores_only_the_known_pillow_issue():
    with open(os.path.join(ROOT, ".github", "workflows", "audit.yml"), encoding="utf-8") as f:
        audit = yaml.safe_load(f)
    assert {"schedule", "pull_request"} <= set(audit[True]) and audit["permissions"] == {"contents": "read"}
    assert "uv.lock" in audit[True]["pull_request"]["paths"]
    # ה-CI עצמו לא נעצר בגלל פגיעות שפורסמה היום בחבילה קיימת
    assert "pip-audit" not in str(_workflow()["jobs"])
    commands = [step.get("run", "") for step in audit["jobs"]["pip-audit"]["steps"]]
    assert [command for command in commands if "pip-audit" in command] == [AUDIT]
    with open(os.path.join(ROOT, ".pre-commit-config.yaml"), encoding="utf-8") as f:
        hooks = [hook for repo in yaml.safe_load(f)["repos"] for hook in repo["hooks"]]
    assert [hook["entry"] for hook in hooks if hook["id"] == "pip-audit"] == [AUDIT]


def test_nothing_calls_the_vulnerable_pillow_module():
    """החריגה נכונה רק כל עוד הקוד לא משתמש ב-ImageMath."""
    found = subprocess.run(["git", "-C", ROOT, "grep", "-l", "ImageMath", "--", "src", "my_scripts", "dev"],
                           capture_output=True, text=True, encoding="utf-8")
    assert found.returncode == 1 and found.stdout == "", found.stdout + found.stderr
