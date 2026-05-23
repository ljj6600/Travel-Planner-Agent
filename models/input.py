from pydantic import BaseModel, Field, field_validator
from typing import Optional, Literal


class TravelPrefs(BaseModel):
    traffic_pref: str = "无偏好"
    hotel_pref: str = "性价比优先"
    rest_schedule: str = "正常作息"
    diet_restriction: str = ""
    is_family_trip: bool = False


class UserInput(BaseModel):
    origin: str = Field(..., min_length=1, description="出发地")
    destination: str = Field(..., min_length=1, description="目的地")
    days: int = Field(..., ge=1, le=15, description="出行天数")
    budget_type: Literal["per_person", "total"]
    budget_amount: int = Field(..., ge=500, description="预算金额")
    style: str = "休闲躺平"
    travel_prefs: TravelPrefs = TravelPrefs()
    travel_time: str = ""
    force_refresh: bool = False
    concurrency: int = 5

    @field_validator("destination")
    @classmethod
    def city_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("目的地不能为空")
        return v.strip()

    @field_validator("days")
    @classmethod
    def days_in_range(cls, v: int) -> int:
        if v < 1 or v > 15:
            raise ValueError("天数必须为 1-15 的整数")
        return v
