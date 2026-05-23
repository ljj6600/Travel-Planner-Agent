"""tp_budget_verify 单元测试"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from tools.budget import budget_verify, build_budget_table


def test_compliant():
    result = budget_verify(total_cost=3350, max_budget=3500, budget_type="per_person")
    assert result["is_compliant"] is True
    assert result["excess_amount"] == 0
    assert result["excess_percent"] == 0


def test_exact_match():
    result = budget_verify(total_cost=3500, max_budget=3500)
    assert result["is_compliant"] is True
    assert result["excess_amount"] == 0


def test_slightly_over():
    result = budget_verify(total_cost=3550, max_budget=3500)
    assert result["is_compliant"] is False
    assert result["excess_amount"] == 50
    assert result["excess_percent"] == 1.4
    assert len(result["suggestions"]) > 0


def test_severely_over():
    result = budget_verify(total_cost=6000, max_budget=3500,
                           items=[{"item": "交通", "amount": 2000},
                                  {"item": "住宿", "amount": 2500}])
    assert result["is_compliant"] is False
    assert result["excess_amount"] == 2500
    assert len(result["suggestions"]) >= 2


def test_zero_budget():
    result = budget_verify(total_cost=1000, max_budget=0)
    assert result["is_compliant"] is False


def test_zero_cost():
    result = budget_verify(total_cost=0, max_budget=3500)
    assert result["is_compliant"] is False


def test_build_budget_table():
    items = [{"item": "交通", "amount": 1200, "is_per_person": True}]
    table = build_budget_table(total_cost=3350, budget_type="per_person", items=items)
    assert table["total_amount"] == 3350
    assert table["budget_type"] == "per_person"
    assert len(table["items"]) == 1
