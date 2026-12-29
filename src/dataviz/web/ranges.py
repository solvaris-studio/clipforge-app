# dataviz/web/ranges.py
#
# 28.12.2026 (2.5, issue 5): טווחי זמן מוכנים לפרק (5 שנים אחרונות, 10 שנים אחרונות, מאז 2000, הכול) וסינון שורות לפי קטגוריה.
# הטווחים מחושבים מהנתונים עצמם (לפני timeline.start / end, כדי שאפשר יהיה גם להרחיב). הסינון נשמר ב-filter של המקור
# בקובץ השינויים - config.yaml וקובץ הנתונים לא משתנים.
import json
import os
from typing import Any, Dict, List, Mapping, Optional

import pandas as pd

from dataviz.web import episodes as de

MAX_CATEGORIES = 40      # עמודה עם יותר ערכים שונים היא לא קטגוריה (שמות, מזהים)
PRESET_YEARS = {"last_5": 5, "last_10": 10}


def preset_ranges(first: pd.Timestamp, last: pd.Timestamp) -> Dict[str, Optional[Dict[str, str]]]:
    """{מזהה: {start, end}}. ריק = מהיום הראשון / עד היום האחרון, כך שנתונים חדשים נכנסים לבד. None = אין נתונים בטווח."""
    def since(day: pd.Timestamp) -> Optional[Dict[str, str]]:
        if day > last:
            return None
        return {"start": day.strftime("%Y-%m-%d") if day > first else "", "end": ""}
    result: Dict[str, Optional[Dict[str, str]]] = {
        name: since(last - pd.DateOffset(years=years) + pd.Timedelta(days=1)) for name, years in PRESET_YEARS.items()}
    result["since_2000"] = since(pd.Timestamp("2000-01-01"))
    result["all"] = {"start": "", "end": ""}
    return result


def presets(folder: str, overrides: Mapping[str, Any]) -> Dict[str, Any]:
    from dataviz.web.data_diff import episode_points
    times = episode_points(folder, overrides)["time"]
    if not len(times):
        raise de.EpisodeError("אין נתונים לפרק.")
    first, last = times.min(), times.max()
    return {"first": first.strftime("%Y-%m-%d"), "last": last.strftime("%Y-%m-%d"), "presets": preset_ranges(first, last)}


def _text(value: Any) -> str:
    return "" if pd.isna(value) else str(value)


def categories(raw: pd.DataFrame, spec: Mapping[str, Any], used: List[str]) -> List[Dict[str, Any]]:
    """העמודות שאפשר לסנן לפיהן: 2 עד MAX_CATEGORIES ערכים שונים, לא עמודת הזמן או הערך. לכל ערך - כמה שורות, והאם הוא נבחר."""
    current = spec.get("filter") or {}
    result = []
    for column in raw.columns:
        chosen = current.get(column)
        if str(column) in used and chosen is None:
            continue
        counts = raw[column].dropna().value_counts()
        if chosen is None and (not 2 <= len(counts) <= MAX_CATEGORIES or pd.api.types.is_float_dtype(raw[column]) or counts.iloc[0] < 2):
            continue
        wanted = chosen if isinstance(chosen, (list, tuple)) else [chosen]
        result.append({"column": str(column), "active": chosen is not None,
                       "values": [{"value": _text(value), "rows": int(count), "on": chosen is None or value in wanted}
                                  for value, count in counts.head(MAX_CATEGORIES * 5).items()]})
    return result


def set_filter(data_dir: str, name: str, source_index: Any, column: Any, values: Any) -> Dict[str, Any]:
    """משאיר במקור רק שורות שבהן column הוא אחד מ-values. כל הערכים = בלי סינון. נכתב רק לקובץ השינויים, ורק אם הפרק נטען."""
    from dataviz.config import ConfigError, load_config
    from dataviz.sources import read_raw, resolved_sources
    from dataviz.web.data import _totals
    folder = de.episode_folder(data_dir, name)
    if folder is None:
        raise de.EpisodeError("הפרק לא נמצא.", status=404)
    overrides = de.load_overrides_for_path(folder)
    config = load_config(os.path.join(folder, "config.yaml"), overrides)
    if not isinstance(source_index, int) or isinstance(source_index, bool) or not 0 <= source_index < len(config["sources"]):
        raise de.EpisodeError("אין מקור כזה.")
    raw = read_raw(resolved_sources(config)[source_index], config["base_dir"])
    if not isinstance(column, str) or column not in raw.columns:
        raise de.EpisodeError(f"אין עמודה כזו במקור: {str(column)[:60]}")
    if not isinstance(values, list) or not values:
        raise de.EpisodeError("צריך להשאיר לפחות ערך אחד.")
    wanted = {str(v) for v in values}
    distinct = raw[column].dropna().unique().tolist()      # הערכים כמו בקובץ (מספר נשאר מספר), כי הסינון משווה אותם
    keep = [value for value in distinct if _text(value) in wanted]
    if not keep:
        raise de.EpisodeError("הערכים שנבחרו לא נמצאים בעמודה.")
    sources = json.loads(json.dumps(config["sources"], default=str))
    rules = dict(sources[source_index].get("filter") or {})
    rules.pop(column, None)
    if len(keep) < len(distinct):
        rules[column] = keep
    if rules:
        sources[source_index]["filter"] = rules
    else:
        sources[source_index].pop("filter", None)
    saved = dict(overrides, sources=sources)
    try:
        _totals(folder, saved)
    except (ConfigError, KeyError, ValueError) as e:
        raise de.EpisodeError("הפרק לא נטען עם הסינון הזה: " + str(e)[:200]) from None
    de._write_overrides(data_dir, name, folder, saved)
    return {"ok": True, "filter": rules}
