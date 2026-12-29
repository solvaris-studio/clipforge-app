# dataviz/charts/bubble_map_race.py
#
# 28.12.2026 (2.5): בועות על מפה - אותה מפה ואותו דירוג כמו map_race, אבל במקום לצבוע את האזור מצוירת עליו בועה ששטחה לפי
# הערך. אזור גדול לא נראה "חזק" יותר רק כי הוא גדול, ואזור קטן עם ערך גבוה נראה היטב.

import math
from typing import Any, List, Mapping, Tuple

import numpy as np
from matplotlib.patches import Ellipse

from dataviz.charts.map_race import MapRace

MAX_RADIUS = 0.11        # רדיוס הבועה הגדולה ביותר - חלק מגובה אזור הנתונים
MIN_RADIUS = 0.006
LEGEND_AT = (0.035, 0.05)
LEGEND_STEPS = (1.0, 0.25)


class BubbleMapRace(MapRace):
    name = "bubble_map_race"

    def build_legend(self) -> None:
        self._legend_ax = None            # במקום סקאלת צבעים - שתי בועות לדוגמה, ב-draw_legend_values

    def legend_swatch(self, x_sw: float, color: Any, striped: bool, hatch_edge: Any) -> Any:
        return super(MapRace, self).legend_swatch(x_sw, color, striped, hatch_edge)

    def _share(self, value: float, vmax: float) -> float:
        if value <= 0:
            return 0.0
        return min(1.0, math.log1p(value) / math.log1p(vmax) if self.log else value / vmax)

    def _radius(self, value: float, vmax: float) -> float:
        """רדיוס לפי השורש - השטח הוא שמייצג את הערך."""
        share = self._share(value, vmax)
        return max(MIN_RADIUS, MAX_RADIUS * math.sqrt(share)) if share > 0 else 0.0

    def _circle(self, x: float, y: float, radius: float, **style: Any) -> Any:
        """עיגול עם רדיוס כחלק מגובה הציר. קנה המידה של המפה שווה בשני הצירים (_fit), אז הוא עגול."""
        low, high = self.ax.get_ylim()
        size = 2 * radius * (high - low)
        return self.dyn(self.ax.add_patch(Ellipse((x, y), size, size, **style)))

    def paint_regions(self, values: np.ndarray, vmax: float, frame: Mapping[str, Any], current: Any) -> None:
        th = self.theme
        self._polys.set_facecolor(th.grid)
        self._polys.set_edgecolor(th.bg)
        self._polys.set_linewidth(0.6)
        bubbles: List[Tuple[float, Any]] = []
        for column, entity in enumerate(self.ctx["entities"]):
            if str(entity) in self._label_at and values[column] > 0:
                bubbles.append((float(values[column]), entity))
        for value, entity in sorted(bubbles, key=lambda item: -item[0]):      # הקטנות מעל הגדולות
            x, y = self._label_at[str(entity)]
            is_current = current is not None and entity == current
            alpha = self.focus(entity, frame)
            self.hit(self._circle(x, y, self._radius(value, vmax), facecolor=self.color(entity), alpha=0.78 * alpha, zorder=3.5,
                                  edgecolor=th.accent if is_current else th.bg, linewidth=2.4 if is_current else 1.0), f"entity:{entity}")

    def draw_legend_values(self, vmax: float) -> None:
        if not (self.ctx.get("map_style") or {}).get("legend"):
            return
        th, ax = self.theme, self.ax
        (left, right), (low, high) = ax.get_xlim(), ax.get_ylim()
        base = low + LEGEND_AT[1] * (high - low)
        center = left + LEGEND_AT[0] * (right - left) + MAX_RADIUS * (high - low) * 0.6
        for step in LEGEND_STEPS:
            radius = self._radius(vmax * step, vmax) * 0.6
            middle = base + radius * (high - low)
            self._circle(center, middle, radius, facecolor="none", edgecolor=th.muted, linewidth=1.0, zorder=6)
            self.dyn(ax.text(center + MAX_RADIUS * 0.75 * (high - low), base + 2 * radius * (high - low), self.fmt(vmax * step), ha="left",
                             va="center", fontsize=8.5, color=th.muted, zorder=6))

    def callout_anchor(self, entity: Any, frame: Mapping[str, Any]) -> Any:
        return (self._label_at[str(entity)], (55, 45), "left") if str(entity) in self._label_at else None
