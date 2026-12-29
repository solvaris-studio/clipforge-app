"""Does this change need the full CI, or is it documentation only? Used by the `changes` job in .github/workflows/ci.yml.

    git diff --name-only HEAD^1 HEAD | python dev/ci_changes.py     # prints code=true or code=false

The workflow itself always runs on a pull request, so the summary check `ci-ok` always reports and can be required before a
merge. A path filter on the workflow would leave a documentation pull request waiting for a check that never starts.
"""
import sys
from typing import Iterable

# documentation files that the tests read
TESTED_DOCS = ("README.md", "docs/video_editor.md")
TESTED_FOLDER = "docs/readme/"


def is_docs(path: str) -> bool:
    return path not in TESTED_DOCS and not path.startswith(TESTED_FOLDER) and (path.endswith(".md") or path.startswith("docs/"))


def needs_ci(paths: Iterable[str]) -> bool:
    """An empty list means the change could not be read, so everything runs."""
    files = [p.strip() for p in paths if p.strip()]
    return not files or any(not is_docs(p) for p in files)


if __name__ == "__main__":
    print(f"code={'true' if needs_ci(sys.stdin) else 'false'}")
