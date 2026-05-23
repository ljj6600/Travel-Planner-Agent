from pydantic import BaseModel, Field


class BudgetConstraint(BaseModel):
    max_budget: float
    is_budget_compliant: bool = False
    avoid_crowd: bool = False


class BudgetPlan(BaseModel):
    transport_cost: float = 0
    accommodation_cost: float = 0
    ticket_cost: float = 0
    dining_cost: float = 0
    local_transit_cost: float = 0
    emergency_fund: float = 0
    total_cost: float = 0
    is_compliant: bool = False
    adjustment_log: list[str] = []
