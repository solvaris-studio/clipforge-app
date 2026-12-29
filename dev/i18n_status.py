# dev/i18n_status.py
#
# 28.12.2026 (2.5): translation status of the web interface, and a file to fill in for a language.
#   uv run python dev/i18n_status.py                 # how much of each language is translated
#   uv run python dev/i18n_status.py es --missing    # the English texts that have no Spanish yet, as JSON ready to fill
#   uv run python dev/i18n_status.py es --merge f.json   # adds the filled file to src/entrypoints/web/i18n/es.json
# How to translate: docs/translating.md
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from utils.shared import ui_catalog  # noqa: E402 - after sys.path


def _path(code):
    return os.path.join(ui_catalog.I18N_DIR, f"{code}.json")


def _strings(code):
    if not os.path.isfile(_path(code)):
        return {}
    with open(_path(code), encoding="utf-8") as f:
        return json.load(f)["strings"]


def missing(code):
    done = _strings(code)
    return [text for text in ui_catalog.source_strings() if text not in done]


def merge(code, new):
    """Writes the language file in the order of the source texts. Texts that no longer exist are dropped; empty ones are skipped."""
    strings = {**_strings(code), **{k: v for k, v in new.items() if isinstance(v, str) and v.strip()}}
    ordered = {text: strings[text] for text in ui_catalog.source_strings() if text in strings}
    with open(_path(code), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"strings": ordered}, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return len(ordered)


def main(argv=None):
    codes = [lang.code for lang in ui_catalog.LANGUAGES if lang.code not in ("he", "en")]
    parser = argparse.ArgumentParser(description="Translation status of the web interface")
    parser.add_argument("code", nargs="?", choices=codes)
    parser.add_argument("--missing", action="store_true")
    parser.add_argument("--merge", metavar="FILE")
    args = parser.parse_args(argv)
    if (args.missing or args.merge) and not args.code:
        parser.error("choose a language")
    if args.merge:
        with open(args.merge, encoding="utf-8") as f:
            print(f"{args.code}: {merge(args.code, json.load(f))} texts")
    if args.missing:
        print(json.dumps({text: "" for text in missing(args.code)}, ensure_ascii=False, indent=1))
        return 0
    total = len(ui_catalog.source_strings())
    bad = 0
    for code in [args.code] if args.code else codes:
        left = len(missing(code))
        issues = ui_catalog.problems(code)
        bad += len(issues)
        print(f"{code}: {total - left}/{total} ({(total - left) * 100 // total}%)" + (f", {len(issues)} problems" if issues else ""))
        for issue in issues[:20]:
            print("  " + issue)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
