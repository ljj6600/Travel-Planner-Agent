from pydantic import BaseModel, Field, field_validator
from typing import Optional, Literal
from datetime import date
import re


class TravelPrefs(BaseModel):
    traffic_pref: str = "无偏好"
    hotel_pref: str = "性价比优先"
    rest_schedule: str = "正常作息"
    diet_restriction: str = Field(default="", max_length=100)
    is_family_trip: bool = False


class UserInput(BaseModel):
    origin: str = Field(..., min_length=1, max_length=20, description="出发地")
    destination: str = Field(..., min_length=1, max_length=20, description="目的地")
    days: int = Field(..., ge=1, le=15, description="出行天数")
    travelers: int = Field(default=2, ge=1, le=20, description="出行人数（默认2人）")
    travel_time: Optional[str] = Field(default=None, max_length=20, description="出行时间/月份")
    budget_type: Literal["per_person", "total"]
    budget_amount: int = Field(..., ge=500, description="预算金额")
    style: str = "休闲躺平"
    travel_prefs: TravelPrefs = TravelPrefs()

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

    @field_validator("travel_time")
    @classmethod
    def validate_travel_time(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return v
        # 允许中文月份/季节/节假日，或 YYYY-MM 格式
        allowed = r'^[\u4e00-\u9fff\d\-~至\s]{1,20}$'
        if not re.match(allowed, v):
            raise ValueError("出行时间格式无效（示例：6月、五一、2026-07）")
        return v[:20]
