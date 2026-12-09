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

        # The view stores a snapshot of days_to_expiry, which goes stale as time
        # passes. Recompute every KPI from the batches table using each row's
        # real expiry_date so the API can never contradict /api/batches.
        live_batches = []
        try:
            batch_resp = requests.get(
                f"{supabase_url}/rest/v1/batches?select=quantity,unit_price_myr,expiry_date,days_to_expiry"
                f"&quantity=gt.0&limit=1000",
                headers=headers,
                timeout=4,
            )
            if batch_resp.ok and isinstance(batch_resp.json(), list):
                live_batches = batch_resp.json()
        except Exception:
            live_batches = []

        if live_batches:
            from datetime import date, datetime

            def _dte(b):
                raw = b.get("expiry_date")
                if raw:
                    try:
                        return (datetime.fromisoformat(str(raw)[:10]).date() - date.today()).days
                    except Exception:
                        pass
                try:
                    return int(b.get("days_to_expiry") or 0)
                except (TypeError, ValueError):
                    return 0

            counter = {"critical": 0, "normal": 0, "markdown": 0, "donation": 0}
            qty_total = 0.0
            wasted = 0.0
            at_risk_value = 0.0
            expected_revenue = 0.0
            for b in live_batches:
                dte = _dte(b)
                qty = float(b.get("quantity") or 0.0)
                price = float(b.get("unit_price_myr") or 0.0)
                qty_total += qty
                if dte < 0:
                    counter["critical"] += 1
                    wasted += qty
                elif dte <= 1:
                    counter["donation"] += 1
                    at_risk_value += qty * price
                    counter["critical"] += 1
                elif dte <= 3:
                    counter["markdown"] += 1
                    at_risk_value += qty * price
                    expected_revenue += qty * price * 0.85
                else:
                    counter["normal"] += 1
                    expected_revenue += qty * price

            return {
                "status": "success",
                "is_mock_data": False,
                "total_batches": len(live_batches),
                "total_food_items": int(qty_total),
                "total_food_rescued": round(float(row.get("salvaged_kg") or 0.0), 1),
                "total_food_wasted": round(wasted, 1),
                "forecast_status": "Active (3-Day Horizon)",
                "source": "supabase_batches_live",
                "critical_batches": counter["critical"],
                "normal_sale_batches": counter["normal"],
                "markdown_batches": counter["markdown"],
                "donation_batches": counter["donation"],
                "at_risk_value_myr": round(at_risk_value, 2),
                "total_expected_revenue_myr": round(expected_revenue, 2),
                "moral_hazard_redirects": int(row.get("moral_hazard_redirects") or 0),
            }

        # View-only fallback (rare: batches table unreachable)
        return {
            "status": "success",
            "is_mock_data": False,
            "total_batches": int(row.get("total_batches") or 0),
            "total_food_items": int(float(row.get("total_inventory_qty") or 0)),
            "total_food_rescued": round(float(row.get("salvaged_kg") or 0.0), 1),
            "total_food_wasted": 0.0,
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

    # Calculate rescued and at-risk metrics from the real expiry dates.
    def _dte(r):
        from datetime import date, datetime
        raw = r.get("expiry_date")
        if raw:
            try:
                return (datetime.fromisoformat(str(raw)[:10]).date() - date.today()).days
            except Exception:
                pass
        try:
            return int(r.get("days_to_expiry") or 5)
        except (TypeError, ValueError):
            return 5

    at_risk_qty = sum(
        float(r.get("quantity") or 0.0)
        for r in records
        if _dte(r) <= 3
    )
    # Food rescued via proactive dynamic markdown and donation
    food_rescued = round(at_risk_qty * 0.85, 1)
    food_wasted = round(
        sum(float(r.get("quantity") or 0.0) for r in records if _dte(r) < 0), 1
    )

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
