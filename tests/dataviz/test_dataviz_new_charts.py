# tests/dataviz/test_dataviz_new_charts.py
#
# 28.12.2026 (2.5): מפת עץ מתחלפת (treemap_race) ובועות על מפה (bubble_map_race).
import json
import os

import numpy as np
import pytest

from dataviz.charts import make_chart
from dataviz.charts.treemap_race import OTHERS, build_tree, layout, text_on
from dataviz.episode import load_episode
from dataviz.plan import build_plan
from dataviz.render import chart_context
from tests.dataviz_visual import BASE, GEO, write_episode

AREA = (0.0, 0.0, 2.0, 1.0)


def test_tile_areas_are_the_values_and_never_overlap():
    items = [(0, 0.4), (1, 0.3), (2, 0.2), (3, 0.1)]
    tree = build_tree(items, 2.0, 1.0)
    tiles = layout(tree, {0: 10, 1: 50, 2: 0, 3: 40}, AREA)
    assert set(tiles) == {0, 1, 3}                                   # ערך 0 - בלי מלבן
    for column, value in ((0, 10), (1, 50), (3, 40)):
        assert tiles[column][2] * tiles[column][3] == pytest.approx(2.0 * value / 100)
    boxes = list(tiles.values())
    for i, (x, y, w, h) in enumerate(boxes):
        for x2, y2, w2, h2 in boxes[i + 1:]:
            assert min(x + w, x2 + w2) - max(x, x2) < 1e-9 or min(y + h, y2 + h2) - max(y, y2) < 1e-9


def test_a_change_of_leader_moves_the_tiles_smoothly():
    # סידור squarified היה מקפיץ את המלבנים ברגע שהמובילה מתחלפת
    tree = build_tree([(i, 1 / 6) for i in range(6)], 2.0, 1.0)
    steps = [layout(tree, {0: 50 + d, 1: 50 - d, 2: 30, 3: 20, 4: 10, 5: 5}, AREA) for d in np.linspace(-5, 5, 41)]
    moved = max(abs(a - b) for before, after in zip(steps, steps[1:]) for c in before for a, b in zip(before[c], after[c]))
    assert moved < 0.02


def test_label_colour_is_readable():
    assert text_on("#ffe680") == "#111111" and text_on("#102040") == "#ffffff"


@pytest.fixture
def draw(tmp_path):
    charts = []

    def run(config, at=0.6):
        folder = write_episode(tmp_path, overrides={**BASE, **config}, name=f"ep{len(charts)}")
        with open(os.path.join(folder, "regions.geojson"), "w", encoding="utf-8") as f:
            json.dump(GEO, f)
        episode = load_episode(folder)
        plan = build_plan(episode, "full")
        chart = make_chart(chart_context(episode))
        charts.append(chart)
        chart.render(plan[int(at * (len(plan) - 1))])
        return chart
    yield run
    for chart in charts:
        chart.close()


def test_treemap_puts_the_rest_in_others(draw):
    chart = draw({"chart": "treemap_race", "ranking": {"top_n": 1}, "labels": {"others": "השאר"}}, at=0.75)
    assert OTHERS in chart._tiles or len(chart._shown) == len(chart.ctx["entities"])
    area = sum(w * h for _x, _y, w, h in chart._tiles.values())
    assert area == pytest.approx(chart._aspect, rel=1e-6)


def test_bubble_area_follows_the_value(draw):
    chart = draw({"chart": "bubble_map_race", "map": {"geojson": "regions.geojson"}})
    assert chart._radius(25, 100) == pytest.approx(chart._radius(100, 100) / 2)
    assert chart._radius(0, 100) == 0
    regions = [r for r in chart.hit_regions() if r["target"].startswith("entity:")]
    assert regions                                                    # לחיצה על בועה בתצוגה פותחת את הצבע של הישות


def test_a_bubble_map_without_a_map_file_is_explained(tmp_path):
    from dataviz.config import ConfigError
    folder = write_episode(tmp_path, overrides={**BASE, "chart": "bubble_map_race"})
    with pytest.raises((ConfigError, ValueError), match="GeoJSON"):
        load_episode(folder)
