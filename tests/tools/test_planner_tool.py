"""tp_route_optimize 单元测试"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from tools.planner import route_optimize, geo_cluster


def test_empty_poi_list():
    result = route_optimize([], max_poi_per_day=8)
    assert result["total_pois"] == 0
    assert result["days"] == 0
    assert result["optimized_routes"] == []


def test_single_poi():
    pois = [{"name": "兵马俑", "lat": 34.38, "lng": 109.27}]
    result = route_optimize(pois)
    assert result["total_pois"] == 1
    assert result["days"] == 1
    assert result["optimized_routes"] == [[0]]
    assert "geohash" in result["reasoning"]
    assert result["source"] != ""


def test_multiple_pois_with_coords():
    pois = [
        {"name": "西安城墙", "lat": 34.2583, "lng": 108.9426},
        {"name": "兵马俑", "lat": 34.3853, "lng": 109.2732},
        {"name": "大雁塔", "lat": 34.2200, "lng": 108.9590},
    ]
    result = route_optimize(pois, max_poi_per_day=2)
    assert result["total_pois"] == 3
    assert result["days"] == 2
    assert len(result["optimized_routes"]) == 2
    for day_indices in result["optimized_routes"]:
        assert len(day_indices) <= 2


def test_max_poi_per_day_enforced():
    pois = [{"name": f"POI{i}", "lat": 30 + i * 0.1, "lng": 120 + i * 0.1} for i in range(10)]
    result = route_optimize(pois, max_poi_per_day=8)
    assert result["days"] == 2
    assert len(result["optimized_routes"][0]) <= 8
    assert len(result["optimized_routes"][1]) <= 8
    assert result["total_pois"] == 10


def test_geo_cluster_no_coords():
    pois = [{"name": "A"}, {"name": "B"}, {"name": "C"}, {"name": "D"}]
    clusters = geo_cluster(pois)
    assert len(clusters) == 1
    assert len(clusters[0]) == 4
