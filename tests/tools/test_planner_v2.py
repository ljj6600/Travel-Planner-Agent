"""tp_route_optimize + geo_cluster 单元测试（v2 适配）"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from tools.planner import route_optimize, geo_cluster, _greedy_nearest_neighbor


# ── Cluster ─────────────────────────────────────────────────


def test_geo_cluster_empty():
    assert geo_cluster([]) == []


def test_geo_cluster_few_pois():
    pois = [{"name": "A", "lat": 34.26, "lng": 108.94}]
    result = geo_cluster(pois)
    assert len(result) == 1
    assert len(result[0]) == 1


def test_geo_cluster_no_coords():
    pois = [{"name": "A"}, {"name": "B"}]
    result = geo_cluster(pois)
    # 无坐标时直接返回一个组
    assert len(result) == 1


# ── Router (route_optimize) ──────────────────────────────────


def test_route_optimize_two():
    """2 个 POI → 单日行程，顺序为 [0, 1]"""
    pois = [{"lat": 34.26, "lng": 108.94}, {"lat": 34.28, "lng": 108.95}]
    result = route_optimize(pois)
    assert result["total_pois"] == 2
    assert result["days"] == 1
    assert result["optimized_routes"][0] == [0, 1]


def test_route_optimize_single():
    """1 个 POI → 单日行程"""
    pois = [{"lat": 34.26, "lng": 108.94}]
    result = route_optimize(pois)
    assert result["total_pois"] == 1
    assert result["days"] == 1
    assert result["optimized_routes"][0] == [0]


def test_greedy_nearest_neighbor_simple():
    dist = [[0, 1, 10], [1, 0, 2], [10, 2, 0]]
    order = _greedy_nearest_neighbor(dist)
    assert order[0] == 0
    assert order[-1] == 2  # 最远的最后去


def test_route_optimize_max_poi_enforced():
    """max_poi_per_day 限制生效"""
    pois = [{"name": f"POI{i}", "lat": 30 + i * 0.1, "lng": 120 + i * 0.1} for i in range(10)]
    result = route_optimize(pois, max_poi_per_day=8)
    assert result["days"] == 2
    assert len(result["optimized_routes"][0]) <= 8
    assert len(result["optimized_routes"][1]) <= 8
    assert result["total_pois"] == 10


def test_route_optimize_empty():
    """空 POI 列表"""
    result = route_optimize([], max_poi_per_day=8)
    assert result["total_pois"] == 0
    assert result["days"] == 0
    assert result["optimized_routes"] == []


def test_route_optimize_reasoning_present():
    """返回结果包含 reasoning 字段"""
    pois = [{"name": "A", "lat": 34.26, "lng": 108.94}]
    result = route_optimize(pois)
    assert "reasoning" in result
    assert result["source"] != ""
