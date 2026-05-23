"""
集成测试：验证工具函数在多参数场景下的端到端行为。
"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from tools.planner import route_optimize
from tools.budget import budget_verify, build_budget_table


# ── route_optimize 集成场景 ─────────────────────────────────


def test_route_full_params():
    """完整参数：多个 POI + 明确指定 max_poi_per_day"""
    pois = [
        {"name": "西安城墙", "lat": 34.2583, "lng": 108.9426},
        {"name": "兵马俑", "lat": 34.3853, "lng": 109.2732},
        {"name": "大雁塔", "lat": 34.2200, "lng": 108.9590},
        {"name": "华清宫", "lat": 34.3650, "lng": 109.2100},
        {"name": "钟楼", "lat": 34.2610, "lng": 108.9420},
    ]
    result = route_optimize(pois, max_poi_per_day=3)
    assert result["total_pois"] == 5
    assert result["days"] == 2  # 5 / 3 → 2 天
    assert len(result["optimized_routes"]) == 2
    assert len(result["optimized_routes"][0]) <= 3
    assert len(result["optimized_routes"][1]) <= 3
    assert result["source"] != ""
    assert "reasoning" in result


def test_route_minimal_params():
    """最小参数：仅传 POI 列表，使用默认 max_poi_per_day=8"""
    pois = [
        {"name": "西湖", "lat": 30.2590, "lng": 120.1550},
        {"name": "灵隐寺", "lat": 30.2450, "lng": 120.1000},
    ]
    result = route_optimize(pois)
    assert result["total_pois"] == 2
    assert result["days"] == 1
    assert result["optimized_routes"][0] == [0, 1]


def test_route_no_coordinates():
    """无坐标 POI → 按原始顺序返回"""
    pois = [{"name": "A"}, {"name": "B"}, {"name": "C"}]
    result = route_optimize(pois)
    assert result["total_pois"] == 3
    assert result["days"] == 1
    assert result["optimized_routes"][0] == [0, 1, 2]


# ── budget_verify 集成场景 ──────────────────────────────────


def test_budget_full_params():
    """完整参数：超标时返回建议"""
    result = budget_verify(
        total_cost=4200, max_budget=3500, budget_type="per_person",
        items=[{"item": "交通", "amount": 1500},
               {"item": "住宿", "amount": 1800},
               {"item": "门票", "amount": 500},
               {"item": "餐饮", "amount": 400}],
    )
    assert result["is_compliant"] is False
    assert result["excess_amount"] == 700
    assert result["excess_percent"] == 20.0
    assert len(result["suggestions"]) >= 2


def test_budget_minimal_params():
    """最小参数：仅 total_cost 和 max_budget"""
    result = budget_verify(total_cost=2000, max_budget=2500)
    assert result["is_compliant"] is True
    assert result["excess_amount"] == 0


def test_budget_compliance_flag():
    """合规标记正确"""
    compliant = budget_verify(total_cost=3000, max_budget=3500)
    assert compliant["is_compliant"] is True

    over = budget_verify(total_cost=4000, max_budget=3500)
    assert over["is_compliant"] is False


# ── 组合场景：路线 + 预算 ────────────────────────────────


def test_route_and_budget_flow():
    """
    模拟完整流程：先规划路线 → 费用估算 → 预算校验
    （不依赖外部数据，仅验证工具函数接口连通性）
    """
    # 1. 路线规划
    pois = [
        {"name": "解放碑", "lat": 29.5583, "lng": 106.5740},
        {"name": "洪崖洞", "lat": 29.5620, "lng": 106.5780},
    ]
    route = route_optimize(pois, max_poi_per_day=5)
    assert route["total_pois"] == 2
    assert route["days"] == 1

    # 2. 模拟费用估算
    # 2 POI, 1 天, 预期总费用
    estimated_cost = 1200 + 300 + 200 + 150 + 50  # 交通+住宿+门票+餐饮+市内

    # 3. 预算校验
    budget_result = budget_verify(
        total_cost=estimated_cost, max_budget=2500, budget_type="per_person",
        items=[{"item": "交通", "amount": 1200},
               {"item": "住宿", "amount": 300},
               {"item": "门票", "amount": 200},
               {"item": "餐饮", "amount": 150},
               {"item": "市内交通", "amount": 50}],
    )
    assert budget_result["is_compliant"] is True
    assert budget_result["excess_amount"] == 0
