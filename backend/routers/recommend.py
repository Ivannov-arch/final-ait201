"""
Recommendation Router — Person 2 Backend API
=============================================
Integrates Person 4's Rule Engine (assign_route) into the FastAPI backend.
Endpoint: POST /api/recommend
"""

from fastapi import APIRouter, Body
from typing import Dict, Any

from src.engine.rule_engine import assign_route, MARKDOWN_TIERS, MARKDOWN_AGGRESSIVE

router = APIRouter(
    tags=["Clearance Recommendation"]
)


@router.post("/api/recommend")
def recommend_action(payload: Dict[str, Any] = Body(...)):
    """
    Computes clearance recommendation (Normal Sale, Dynamic Markdown, Donation)
    based on days to expiry, 3-day forecast demand, stock surplus, and anti-moral-hazard quota.
    """
    dte = int(payload.get("days_to_expiry", payload.get("dteNum", 5)))
    qty = float(payload.get("quantity", payload.get("stockQty", 25.0)))
    unit_price = float(payload.get("unit_price_myr", payload.get("unitPrice", 10.0)))
    demand = float(payload.get("demand_forecast_3d", payload.get("forecast_demand", 15.0)))
    total_surplus = float(payload.get("total_surplus_volume", 0.0))
    donated_so_far = float(payload.get("cumulative_donated_volume", 0.0))
    risk_label = payload.get("risk_label") or payload.get("riskType") or payload.get("risk")

    decision = assign_route(
        days_to_expiry=dte,
        quantity=qty,
        demand_forecast_3d=demand,
        unit_price_myr=unit_price,
        total_surplus_volume=total_surplus,
        cumulative_donated_volume=donated_so_far,
        risk_label=risk_label,
    )

    moral_hazard = bool(decision.get("moral_hazard_flag", False))
    actual_frac = float(decision.get("discount_fraction") or 0.0)
    if dte < 0:
        preview_frac = 0.0
    elif dte <= 1:
        preview_frac = MARKDOWN_AGGRESSIVE if moral_hazard else MARKDOWN_TIERS[1]
    else:
        preview_frac = MARKDOWN_TIERS.get(dte, actual_frac if actual_frac > 0 else 0.15)
    preview_price = 0.0 if dte < 0 else round(max(unit_price, 0.0) * (1.0 - preview_frac), 2)
    preview_value = round(preview_price * max(qty, 0.0), 2)

    return {
        "status": "success",
        "recommended_route": decision.get("recommended_route"),
        "discount_percent": decision.get("discount_percent"),
        "discount_fraction": decision.get("discount_fraction"),
        "discounted_price_myr": decision.get("discounted_price_myr"),
        "channel": decision.get("channel"),
        "moral_hazard_flag": moral_hazard,
        "reason": decision.get("reason"),
        "expected_value_myr": decision.get("expected_value_myr"),
        "markdown_preview": {
            "discount_percent": round(preview_frac * 100.0, 1),
            "discount_fraction": round(preview_frac, 4),
            "discounted_price_myr": preview_price,
            "expected_value_myr": preview_value,
        },
        "source": "rule-engine-v1",
    }
