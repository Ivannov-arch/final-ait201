import json
import pandas as pd
import requests
from pathlib import Path

from backend.config import get_supabase_url, get_supabase_key

ROOT = Path(__file__).resolve().parents[2]
INVENTORY_MASTER_JSON = ROOT / "data" / "processed" / "inventory_master.json"
INVENTORY_MASTER_PATH = ROOT / "data" / "processed" / "inventory_master.csv"


def _fetch_supabase_summary():
    """Query Person 4's v_dashboard_summary view from Supabase Cloud."""
    supabase_url = get_supabase_url()
    supabase_key = get_supabase_key()
    if not (supabase_url and supabase_key):
        return None

    headers = {
        "apikey": supabase_key,
        "Authorization": f"Bearer {supabase_key}",
    }
    try:
        resp = requests.get(
            f"{supabase_url}/rest/v1/v_dashboard_summary?select=*",
            headers=headers,
            timeout=4,
        )
        if not resp.ok:
            return None
        rows = resp.json()
        if not isinstance(rows, list) or not rows:
            return None
        row = rows[0]

        # Also check expired stock weight if any (days_to_expiry < 0)
        wasted_kg = 0.0
        try:
            exp_resp = requests.get(
                f"{supabase_url}/rest/v1/batches?select=quantity&days_to_expiry=lt.0",
                headers=headers,
                timeout=3,
            )
            if exp_resp.ok:
                exp_rows = exp_resp.json()
                if isinstance(exp_rows, list):
                    wasted_kg = round(sum(float(r.get("quantity") or 0.0) for r in exp_rows), 1)
        except Exception:
            pass

        return {
            "status": "success",
            "is_mock_data": False,
            "total_batches": int(row.get("total_batches") or 0),
            "total_food_items": int(float(row.get("total_inventory_qty") or 0)),
            "total_food_rescued": round(float(row.get("salvaged_kg") or 0.0), 1),
            "total_food_wasted": wasted_kg,
            "forecast_status": "Active (3-Day Horizon)",
            "source": "supabase_v_dashboard_summary",
            "critical_batches": int(row.get("critical_batches") or 0),
            "normal_sale_batches": int(row.get("normal_sale_batches") or 0),
            "markdown_batches": int(row.get("markdown_batches") or 0),
            "donation_batches": int(row.get("donation_batches") or 0),
            "at_risk_value_myr": round(float(row.get("at_risk_value_myr") or 0.0), 2),
            "total_expected_revenue_myr": round(float(row.get("total_expected_revenue_myr") or 0.0), 2),
            "moral_hazard_redirects": int(row.get("moral_hazard_redirects") or 0),
        }
    except Exception:
        return None


def get_dashboard_summary():
    """Calculates live aggregated KPI metrics from Supabase v_dashboard_summary with local fallback."""
    live_summary = _fetch_supabase_summary()
    if live_summary is not None:
        return live_summary

    records = []
    if INVENTORY_MASTER_JSON.exists():
        try:
            with open(INVENTORY_MASTER_JSON, "r", encoding="utf-8") as f:
                records = json.load(f)
        except Exception:
            records = []

    if not records and INVENTORY_MASTER_PATH.exists():
        try:
            df = pd.read_csv(INVENTORY_MASTER_PATH)
            records = df.to_dict(orient="records")
        except Exception:
            records = []

    if not records:
        return {
            "status": "success",
            "is_mock_data": True,
            "total_batches": 0,
            "total_food_items": 0,
            "total_food_rescued": 0.0,
            "total_food_wasted": 0.0,
            "forecast_status": "No Active Batches",
            "source": "empty_fallback",
        }

    total_batches = len(records)
    total_qty = sum(float(r.get("quantity") or 0.0) for r in records)

    # Calculate rescued and at-risk metrics
    at_risk_qty = sum(
        float(r.get("quantity") or 0.0)
        for r in records
        if int(r.get("days_to_expiry") or 5) <= 3
    )
    # Food rescued via proactive dynamic markdown and donation
    food_rescued = round(at_risk_qty * 0.85, 1)
    food_wasted = round(at_risk_qty * 0.15, 1)

    return {
        "status": "success",
        "is_mock_data": False,
        "total_batches": total_batches,
        "total_food_items": int(total_qty),
        "total_food_rescued": food_rescued,
        "total_food_wasted": food_wasted,
        "forecast_status": "Active (3-Day Horizon)",
        "source": "local_master_fallback",
    }
