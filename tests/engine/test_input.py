import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from models.input import UserInput, TravelPrefs


def test_user_input_valid():
    ui = UserInput(
        origin="北京", destination="西安", days=4,
        budget_type="per_person", budget_amount=3500, style="人文古迹",
    )
    assert ui.origin == "北京"
    assert ui.days == 4
    assert ui.budget_amount == 3500
    assert ui.travelers == 2  # 默认值
    assert ui.travel_time is None  # 默认值


def test_user_input_with_travelers():
    ui = UserInput(
        origin="广州", destination="南昌", days=3, travelers=2,
        budget_type="total", budget_amount=3500,
        travel_time="五一",
    )
    assert ui.travelers == 2
    assert ui.travel_time == "五一"


def test_user_input_days_invalid():
    import pytest
    with pytest.raises(ValueError):
        UserInput(
            origin="北京", destination="西安", days=20,
            budget_type="per_person", budget_amount=3500,
        )


def test_user_input_budget_too_low():
    import pytest
    with pytest.raises(ValueError):
        UserInput(
            origin="北京", destination="西安", days=3,
            budget_type="per_person", budget_amount=100,
        )


def test_travel_prefs_defaults():
    prefs = TravelPrefs()
    assert prefs.traffic_pref == "无偏好"
    assert prefs.hotel_pref == "性价比优先"
    assert prefs.is_family_trip is False


def test_user_input_default_style():
    ui = UserInput(
        origin="上海", destination="杭州", days=2,
        budget_type="total", budget_amount=2000,
    )
    assert ui.style == "休闲躺平"
