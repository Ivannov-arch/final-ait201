from typing import Optional
from pydantic import BaseModel


class DashboardSummary(BaseModel):
    status: str
    is_mock_data: bool
    total_batches: int
    total_food_items: int
    total_food_rescued: float
    total_food_wasted: float
    forecast_status: str
    source: Optional[str] = None
    critical_batches: Optional[int] = None
    normal_sale_batches: Optional[int] = None
    markdown_batches: Optional[int] = None
    donation_batches: Optional[int] = None
    at_risk_value_myr: Optional[float] = None
    total_expected_revenue_myr: Optional[float] = None
    moral_hazard_redirects: Optional[int] = None