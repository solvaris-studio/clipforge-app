# dataviz/charts/treemap_race.py
#
# 28.12.2026 (2.5): מפת עץ מתחלפת - מלבן לכל ישות, השטח שלו הוא הנתח שלה מהסכום הכולל ברגע הנוכחי, והשאר ב"אחרים".
# סידור רגיל (squarified) מחושב מחדש בכל פריים ומקפיץ מלבנים ממקום למקום; כאן החלוקה נקבעת פעם אחת לכל הסרטון (מי ליד
# מי, ואיזה חתך אופקי), ובכל פריים זזים רק הגבולות - תנועה רציפה, וגם כל פריים מצויר לבד בתהליך אחר.

import math
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from matplotlib.colors import to_rgb
from matplotlib.patches import Rectangle

from dataviz.charts.base import BaseChart, round_half_up

GAP = 0.004                    # רווח בין מלבנים (חלק מגובה האזור)
LABEL_MIN_POINTS = 8.0         # שם שלא נכנס בגודל הזה - בלי תווית
LABEL_MAX_POINTS = 30.0
MAX_TILES = 40
OTHERS = -1

Rect = Tuple[float, float, float, float]          # x, y, רוחב, גובה (y מלמטה)
# עלה: אינדקס העמודה. צומת: (חתך אנכי?, צד ראשון, צד שני)
Tree = Any


def build_tree(items: Sequence[Tuple[int, float]], width: float, height: float) -> Tree:
    """חלוקה בינארית קבועה: בכל שלב שני חלקים עם משקל קרוב ככל האפשר, והחתך על הצלע הארוכה (לפי המשקל הממוצע)."""
    if len(items) == 1:
        return items[0][0]
    total = sum(weight for _i, weight in items) or 1.0
    best, running, split = math.inf, 0.0, 1
    for k in range(1, len(items)):
        running += items[k - 1][1]
        if abs(running - total / 2) < best:
            best, split = abs(running - total / 2), k
    share = max(0.02, min(0.98, sum(weight for _i, weight in items[:split]) / total))
    vertical = width >= height
    first = (width * share, height) if vertical else (width, height * share)
    second = (width * (1 - share), height) if vertical else (width, height * (1 - share))
    return vertical, build_tree(items[:split], *first), build_tree(items[split:], *second)


def layout(tree: Tree, values: Mapping[int, float], rect: Rect) -> Dict[int, Rect]:
    """המלבן של כל עלה לפי הערכים ברגע הזה. ערך 0 - בלי מלבן."""
    def total(node: Tree) -> float:
        return max(values.get(node, 0.0), 0.0) if isinstance(node, int) else total(node[1]) + total(node[2])
    result: Dict[int, Rect] = {}

    def place(node: Tree, area: Rect) -> None:
        x, y, w, h = area
        if isinstance(node, int):
            if total(node) > 0:
                result[node] = area
            return
        vertical, first, second = node
        a, b = total(first), total(second)
        if a + b <= 0:
            return
        share = a / (a + b)
        if vertical:
            place(first, (x, y, w * share, h))
            place(second, (x + w * share, y, w * (1 - share), h))
        else:                                       # הגדול למעלה
            place(first, (x, y + h * (1 - share), w, h * share))
            place(second, (x, y, w, h * (1 - share)))
    place(tree, rect)
    return result


def text_on(color: Any) -> str:
    """שחור או לבן - מה שקריא יותר על הצבע (בהירות יחסית לפי WCAG)."""
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in to_rgb(color))
    return "#111111" if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.18 else "#ffffff"


class TreemapRace(BaseChart):
    name = "treemap_race"
    CARD_AT = (0.985, 0.03, "right", "bottom")
    TOAST_AT = (0.5, 0.06, "center", "bottom")
    OUTRO_AT = (0.985, 0.03, "right", "bottom")

    def setup_data_axes(self) -> None:
        ax = self.ax
        ax.set_facecolor(self.theme.bg)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        for spine in ax.spines.values():
            spine.set_visible(False)
        box = ax.get_position()
        fig_w, fig_h = self.fig.get_size_inches()
        self._height_points = box.height * fig_h * 72
        self._aspect = (box.width * fig_w) / max(box.height * fig_h, 1e-9)
        ax.set_xlim(0, self._aspect)
        ax.set_ylim(0, 1)
        self._cum = np.maximum(np.nan_to_num(np.asarray(self.ctx["cum"], dtype=float)), 0.0)
        totals = self._cum.sum(axis=1, keepdims=True)
        shares = np.divide(self._cum, totals, out=np.zeros_like(self._cum), where=totals > 0)
        # מי מקבל מלבן: כל מי שהיה ב-top_n ברגע כלשהו (לפי הנתח הגדול ביותר שלו, עד MAX_TILES); כל השאר ב"אחרים"
        top = min(self.top_n, shares.shape[1])
        ever = {int(c) for row in np.argsort(-shares, axis=1, kind="stable")[:, :top] for c in row}
        peak = shares.max(axis=0)
        self._shown = sorted((c for c in ever if peak[c] > 0), key=lambda c: (-peak[c], c))[:MAX_TILES]
        mean = shares.mean(axis=0)
        items = sorted(((c, float(mean[c])) for c in self._shown), key=lambda item: (-item[1], item[0]))
        items.append((OTHERS, max(0.0, 1.0 - sum(weight for _c, weight in items))))
        self._tree = build_tree(items, self._aspect, 1.0)
        self._tiles: Dict[int, Rect] = {}

    def _values(self, x: float) -> np.ndarray:
        low = min(max(int(math.floor(x)), 0), len(self._cum) - 1)
        high = min(low + 1, len(self._cum) - 1)
        return self._cum[low] * (1 - (x - low)) + self._cum[high] * (x - low)

    def _place(self, frame: Mapping[str, Any]) -> Tuple[Dict[int, float], float]:
        row = self._values(float(frame["x"]))
        whole = float(row.sum())
        values = {c: float(row[c]) for c in self._shown}
        rest = whole - sum(values.values())
        values[OTHERS] = rest if rest > whole * 0.001 else 0.0
        self._tiles = layout(self._tree, values, (0.0, 0.0, self._aspect, 1.0))
        return values, whole

    def _label(self, rect: Rect, lines: List[str], color: str, alpha: float, bold: bool) -> None:
        """השם, הערך והאחוז בגודל שנכנס למלבן; כשאין מקום לכל השורות - פחות שורות."""
        x, y, w, h = rect
        for count in range(len(lines), 0, -1):
            text = lines[:count]
            longest = max(len(line) * (1.0 if i == 0 else 0.75) for i, line in enumerate(text))
            size = min(LABEL_MAX_POINTS, w * self._height_points * 0.86 / (0.62 * max(longest, 1)),
                       h * self._height_points * 0.8 / (1.25 * (1 + 0.75 * (count - 1))))
            if size < LABEL_MIN_POINTS:
                continue
            block = size * 1.25 * (1 + 0.75 * (count - 1))
            top = y + h / 2 + block / 2 / self._height_points
            for i, line in enumerate(text):
                points = size if i == 0 else size * 0.75
                self.dyn(self.ax.text(x + w / 2, top - (points * 1.25 / 2) / self._height_points, line, ha="center", va="center",
                                      fontsize=points, color=color, alpha=alpha, fontweight="bold" if i == 0 or bold else "normal", zorder=5))
                top -= points * 1.25 / self._height_points
            return

    def draw_data(self, frame: Mapping[str, Any], highlight_current: bool) -> None:
        ax, th = self.ax, self.theme
        values, whole = self._place(frame)
        current = frame.get("current") if highlight_current else None
        entities = self.ctx["entities"]
        for column, (x, y, w, h) in self._tiles.items():
            others = column == OTHERS
            entity: Optional[Any] = None if others else entities[column]
            if w <= GAP or h <= GAP:
                continue
            is_current = not others and entity == current
            alpha = 1.0 if others else self.focus(entity, frame)
            color = th.grid if others else self.color(entity)
            inner = (x + GAP / 2, y + GAP / 2, w - GAP, h - GAP)
            tile = self.dyn(ax.add_patch(Rectangle(inner[:2], inner[2], inner[3], facecolor=color, alpha=alpha, zorder=3,
                                                   edgecolor=th.accent if is_current else "none", linewidth=3 if is_current else 0)))
            if not others:
                self.hit(tile, f"entity:{entity}")
                if self.is_striped(entity):
                    self.dyn(ax.add_patch(Rectangle(inner[:2], inner[2], inner[3], facecolor="none", hatch="////", linewidth=0,
                                                    edgecolor=(*th.hatch_rgb, th.hatch_alpha), zorder=3.5)))
            label = inner
            if not others and min(w, h) * self._height_points > 70:      # התמונה בראש מלבן גדול, והטקסט מתחתיה
                pixels = min(w, h) * self._height_points / 72 * self.fig.dpi * 0.3
                if self.draw_image(entity, (x + w / 2, y + h * 0.95), pixels, align=(0.5, 1), alpha=alpha):
                    label = (inner[0], inner[1], inner[2], inner[3] * 0.62)
            name = str(self.ctx["labels"].get("others") or "") if others else str(entity)
            share = f"{round_half_up(values[column] / whole * 100):.0f}%"
            self._label(label, [name, self.fmt(values[column]), share] if name else [share], th.ink if others else text_on(color), alpha, is_current)

    def callout_anchor(self, entity: Any, frame: Mapping[str, Any]) -> Any:
        column = self._index.get(entity)
        if column not in self._tiles:
            return None
        x, y, w, h = self._tiles[column]
        left = x + w / 2 > self._aspect / 2
        return (x + w / 2, y + h / 2), (-70 if left else 70, 40), "right" if left else "left"
