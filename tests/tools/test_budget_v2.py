"""tp_budget_verify + build_budget_table 单元测试（v2 适配）"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from tools.budget import budget_verify, build_budget_table
from models.budget import BudgetPlan, BudgetConstraint


# ── BudgetPlan / BudgetConstraint 模型 ──────────────────────


def test_budget_plan_defaults():
    plan = BudgetPlan()
    assert plan.total_cost == 0
    assert plan.is_compliant is False
    assert plan.adjustment_log == []


def test_budget_plan_custom():
    plan = BudgetPlan(
        transport_cost=1200, accommodation_cost=840,
        ticket_cost=200, dining_cost=600, local_transit_cost=200,
        total_cost=3040, is_compliant=True,
    )
    assert plan.total_cost == 3040
    assert plan.is_compliant is True


def test_budget_constraint_defaults():
    c = BudgetConstraint(max_budget=3500)
    assert c.max_budget == 3500
    assert c.is_budget_compliant is False


# ── budget_verify ────────────────────────────────────────────


def test_budget_compliant():
    result = budget_verify(total_cost=3040, max_budget=3500, budget_type="per_person")
    assert result["is_compliant"] is True
    assert result["excess_amount"] == 0
    assert result["excess_percent"] == 0


def test_budget_exact_match():
    result = budget_verify(total_cost=3500, max_budget=3500)
    assert result["is_compliant"] is True
    assert result["excess_amount"] == 0


def test_budget_overrun():
    result = budget_verify(
        total_cost=5300, max_budget=3000, budget_type="per_person",
        items=[{"item": "交通", "amount": 1500},
               {"item": "住宿", "amount": 2000},
               {"item": "门票", "amount": 500},
               {"item": "餐饮", "amount": 1000},
               {"item": "市内交通", "amount": 300}],
    )
    assert result["is_compliant"] is False
    assert result["excess_amount"] > 0
    assert len(result["suggestions"]) > 0


def test_budget_zero_budget():
    result = budget_verify(total_cost=1000, max_budget=0)
    assert result["is_compliant"] is False


def test_budget_zero_cost():
    result = budget_verify(total_cost=0, max_budget=3500)
    assert result["is_compliant"] is False


# ── build_budget_table ──────────────────────────────────────


def test_budget_table_basic():
    items = [{"item": "往返大交通", "amount": 1200, "is_per_person": True},
             {"item": "住宿", "amount": 840, "is_per_person": True},
             {"item": "门票", "amount": 200, "is_per_person": True},
             {"item": "餐饮", "amount": 600, "is_per_person": True},
             {"item": "市内交通", "amount": 200, "is_per_person": True},
             {"item": "应急基金", "amount": 100, "is_per_person": True}]
    table = build_budget_table(total_cost=3140, budget_type="per_person", items=items)
    assert table["total_amount"] == 3140
    assert table["budget_type"] == "per_person"
    assert len(table["items"]) == 6


def test_budget_table_no_items():
    table = build_budget_table(total_cost=0, budget_type="total")
    assert table["total_amount"] == 0
    assert table["items"] == []
