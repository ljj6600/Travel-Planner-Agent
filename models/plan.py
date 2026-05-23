from pydantic import BaseModel
from typing import Optional


class DataSource(BaseModel):
    type: str
    name: str
    url: str
    confidence: float = 0.0
    verified_at: str = ""


class VerificationSummary(BaseModel):
    all_verified: bool = False
    scenic_spots_verified: int = 0
    transport_routes_verified: int = 0
    hotels_verified: int = 0
    data_sources: list[DataSource] = []


class RoutePoint(BaseModel):
    day: int
    order: int
    segment_index: int = 0
    name: str
    lat: Optional[float] = None
    lng: Optional[float] = None


class BudgetItem(BaseModel):
    item: str
    amount: float
    is_per_person: bool = False
    note: str = ""


class BudgetTable(BaseModel):
    total_amount: float = 0
    error_range: float = 0.1
    budget_type: str = "per_person"
    items: list[BudgetItem] = []


class Segment(BaseModel):
    period: str
    activity: str
    duration: str
    transport: str = ""
    cost: float = 0
    reasoning: str = ""
    verification: str = ""


class DailyPlan(BaseModel):
    day: int
    theme: str = ""
    segments: list[Segment] = []
    summary: str = ""


class TripPlan(BaseModel):
    origin: str
    destination: str
    days: int
    style: str
    total_budget: float
    verification_summary: VerificationSummary
    daily_plan: list[DailyPlan] = []
    budget_table: BudgetTable
    route_points: list[RoutePoint] = []
    tips: list[str] = []
