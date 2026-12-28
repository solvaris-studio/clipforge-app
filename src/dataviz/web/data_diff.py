# dataviz/web/data_diff.py
#
# 28.12.2026 (2.5): מה השתנה בין שתי גרסאות של הנתונים של פרק - אילו תאריכים וישויות נוספו, נמחקו או קיבלו ערך אחר,
# לפני שמרנדרים מחדש. השוואת הסכומים (data.compare_data) מראה כמה השתנה בסוף; כאן רואים איפה. לקריאה בלבד.
import os
from typing import Any, Dict, List, Mapping

import pandas as pd

MAX_ROWS = 40          # דוגמאות בטבלה - השינויים הגדולים; המונים הם של הכול
KEYS = ["time", "entity"]


def episode_points(folder: str, overrides: Mapping[str, Any]) -> pd.DataFrame:
    """כל נקודות הנתונים של הפרק, מכל המקורות: [time, entity, value] - אחרי המיפוי והסינון, לפני צבירה ותיקונים."""
    from dataviz.config import load_config
    config = load_config(os.path.join(folder, "config.yaml"), dict(overrides))
    return config_points(config)


def config_points(config: Mapping[str, Any]) -> pd.DataFrame:
    from dataviz.sources import read_table, resolved_sources
    missing = str((config.get("data") or {}).get("missing") or "zero")
    tables = [read_table(spec, str(config["base_dir"]), missing)[["time", "entity", "value"]] for spec in resolved_sources(config)]
    points = pd.concat(tables, ignore_index=True)
    points["entity"] = points["entity"].astype(str)
    return points


def table_changes(before: pd.DataFrame, after: pd.DataFrame) -> Dict[str, Any]:
    """{added, removed, changed, same, before / after: טווח התאריכים, rows: [{date, entity, kind, before, after}]}.
    כמה שורות לאותו תאריך וישות מסתכמות (כך גם המנוע מצייר אותן)."""
    old, new = (frame.groupby(KEYS, sort=False)["value"].sum() for frame in (before, after))
    both = pd.DataFrame({"before": old, "after": new})          # איחוד לפי (תאריך, ישות); חסר = NaN
    added = both["before"].isna()
    removed = both["after"].isna()
    scale = both.abs().max(axis=1)
    changed = ~added & ~removed & ((both["after"] - both["before"]).abs() > scale * 1e-9)
    both["kind"] = "same"
    for name, mask in (("added", added), ("removed", removed), ("changed", changed)):
        both.loc[mask, "kind"] = name
    different = both[both["kind"] != "same"].copy()
    different["size"] = (different["after"].fillna(0.0) - different["before"].fillna(0.0)).abs()
    biggest = different.sort_values("size", ascending=False, kind="stable").head(MAX_ROWS).sort_index(kind="stable")
    rows: List[Dict[str, Any]] = [
        {"date": time.strftime("%Y-%m-%d"), "entity": entity, "kind": row["kind"],
         "before": None if pd.isna(row["before"]) else float(row["before"]), "after": None if pd.isna(row["after"]) else float(row["after"])}
        for (time, entity), row in biggest.iterrows()]
    return {"added": int(added.sum()), "removed": int(removed.sum()), "changed": int(changed.sum()),
            "same": int((both["kind"] == "same").sum()), "before": _range(before), "after": _range(after), "rows": rows}


def _range(frame: pd.DataFrame) -> List[str]:
    return [frame["time"].min().strftime("%Y-%m-%d"), frame["time"].max().strftime("%Y-%m-%d")] if len(frame) else []


def episode_changes(folder: str, before: Mapping[str, Any], after: Mapping[str, Any]) -> Dict[str, Any]:
    """ההבדל בנתונים בין שני קובצי שינויים של אותו פרק."""
    return table_changes(episode_points(folder, before), episode_points(folder, after))
