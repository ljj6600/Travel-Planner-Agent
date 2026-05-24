"""tp_budget_verify — 刚性预算合规校验（确定性算法）"""
import logging

logger = logging.getLogger("tools.budget")


def _to_float(v) -> float:
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v)
        except (ValueError, TypeError):
            pass
    return 0.0


def budget_verify(
    total_cost: float,
    max_budget: float,
    budget_type: str = "per_person",
    items: list | None = None,
    travelers: int = 1,
) -> dict:
    """tp_budget_verify 工具入口

    刚性预算合规校验。AI 汇总完费用后调用此工具验证，结果只读。

    Args:
        total_cost: 总费用（元，所有人的总合）
        max_budget: 用户设定预算上限（元）
        budget_type: "per_person" | "total"
        items: 费用项明细，格式 [{"item": str, "amount": float, "is_per_person": bool}]
        travelers: 出行人数（仅 budget_type=per_person 时使用）

    Returns:
        {"is_compliant": bool, "excess_amount": float,
         "excess_percent": float, "suggestions": [str], "per_person_cost": float}
    """
    total = _to_float(total_cost)
    budget = _to_float(max_budget)
    travelers = max(1, int(travelers))

    if total <= 0:
        return {
            "is_compliant": False,
            "excess_amount": 0,
            "excess_percent": 0,
            "suggestions": ["总费用无效，请重新计算"],
        }

    if budget <= 0:
        return {
            "is_compliant": False,
            "excess_amount": total,
            "excess_percent": 100.0,
            "suggestions": ["预算金额无效，请设定 ≥500 元的预算"],
        }

    # 人均费用计算（用于 per_person 模式）
    per_person_cost = round(total / travelers, 2) if travelers > 0 else total
    effective_budget = budget * travelers if budget_type == "per_person" else budget

    excess = total - effective_budget
    is_compliant = total <= effective_budget
    excess_percent = 0.0 if is_compliant else round((excess / effective_budget) * 100, 1)

    # 数据质量检查：当有门票项但价格异常（≤1元）且无来源时标记
    data_quality_warning = None
    if items:
        ticket_items = [i for i in items if '门票' in i.get('item', '') or '票' in i.get('item', '')]
        if ticket_items:
            zero_or_one = [i for i in ticket_items if _to_float(i.get('amount', 0)) <= 1]
            if len(zero_or_one) > len(ticket_items) * 0.5 and len(ticket_items) >= 3:
                data_quality_warning = "超过50%的门票价格为异常值（≤1元），请核实门票数据是否准确"

    suggestions = []
    if not is_compliant and items:
        sorted_items = sorted(items, key=lambda i: _to_float(i.get("amount", 0)), reverse=True)
        if sorted_items:
            top = sorted_items[0]
            if _to_float(top.get("amount", 0)) >= excess:
                suggestions.append(
                    f"考虑降低「{top.get('item','')}」费用（当前{_to_float(top.get('amount',0)):.0f}元）"
                )
        suggestions.append(f"减少1天行程（可节省约{max(200, int(excess/2))}元）")
        suggestions.append(f"换经济型住宿或放宽预算至{int(total + 100)}元")
    elif not is_compliant:
        suggestions.append(f"超出预算{excess:.0f}元，建议增加预算或减少天数")

    result = {
        "is_compliant": is_compliant,
        "excess_amount": round(max(0, excess), 2),
        "excess_percent": excess_percent,
        "per_person_cost": per_person_cost,
        "suggestions": suggestions,
    }
    if data_quality_warning:
        result["data_quality_warning"] = data_quality_warning
    return result


def build_budget_table(
    total_cost: float,
    budget_type: str,
    items: list | None = None,
) -> dict:
    """生成预算表格结构（可选辅助方法）

    Returns:
        {"total_amount": float, "budget_type": str, "items": [...]}
    """
    return {
        "total_amount": round(total_cost, 2),
        "budget_type": budget_type,
        "items": items or [],
    }
