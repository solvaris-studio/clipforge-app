# Translating ClipForge

ClipForge can be shown in more languages. Each language is one file, `src/entrypoints/web/i18n/<code>.json`, and it is keyed by the English text, so you do not need to know Hebrew:

```json
{"strings": {"Publishing form": "Formulario de publicación", "Filter ($1)": "Filtro ($1)"}}
```

A text that is missing from the file is shown in English, so a partial translation already works.

## Fix a translation

Find the English text in the file of your language, change the value next to it and open a pull request, or [open an issue](https://github.com/solvaris-studio/clipforge-app/issues) with the text as you see it and what it should say. Files marked as translated by AI have not been checked by a native speaker, so corrections are welcome.

Rules that the tests check (`tests/web/test_web_ui_languages.py`):

- Keep `$1`, `$2` and `{name}` exactly as they are. They are replaced with a number or a name. Their order may change.
- Do not change the keys.
- Do not leave Hebrew in a value.

Names of products and technical terms (YouTube, FFmpeg, NVENC, LUT, HDR, bitrate) stay as they are.

## Work on a whole language

```bash
uv run python dev/i18n_status.py                        # how much of each language is done
uv run python dev/i18n_status.py es --missing > todo.json   # the texts that are still missing
uv run python dev/i18n_status.py es --merge todo.json   # after you filled in the values
```

A new language needs one line in `LANGUAGES` in `src/utils/shared/ui_catalog.py`: its code, its own name, the writing direction and the locale for dates. The language appears in the picker (the theme button in the top bar) once its file exists.

The names of the scripts use the same files, without the icon in front of the text. The README has a version for every language in `docs/readme/README.<code>.md`, so a new language needs one too (`tests/infra/test_readme_languages.py`). The rest of the documentation is in English.
