"""
Dispatch & Logistics Router — Person 2 & Person 5 Integration
=============================================================
Computes smart receiver matching, cargo volume estimation, and OSRM driving routes.
Endpoint: GET /api/dispatch-route/{batch_id}
"""

import math
import requests
from fastapi import APIRouter, HTTPException, Query, Body
from typing import Optional

from backend.config import get_supabase_url, get_supabase_key
from backend.services.batch_service import get_batch_by_id
from src.ml.dispatch_estimator import estimate_dispatch_cargo

router = APIRouter(
    tags=["Smart Dispatch & Routing"]
)

STORE_LOCATION = {
    "name": "FreshGuard Kota Damansara Hub (MY-KL-001)",
    "address": "Kota Damansara, Petaling Jaya, Selangor",
    "lat": 3.1517,
    "lng": 101.5947
}

RECEIVERS = [
    {
        "id": "REC-01",
        "name": "Kechara Soup Kitchen",
        "location": "Jalan Imbi, Bukit Bintang, KL",
        "lat": 3.1448,
        "lng": 101.7139,
        "capacity_kg": 250,
        "available_kg": 160,
        "cold_storage": False,
        "accepted_categories": ["Produce", "Fruits", "Vegetables", "Bakery", "Prepared Food"]
    },
    {
        "id": "REC-02",
        "name": "The Lost Food Project (TLFP)",
        "location": "Seksyen 5, Kota Damansara, PJ",
        "lat": 3.1585,
        "lng": 101.5892,
        "capacity_kg": 500,
        "available_kg": 380,
        "cold_storage": True,
        "accepted_categories": ["Produce", "Dairy", "Meat", "Seafood", "Bakery", "Grains & Pulses"]
    },
    {
        "id": "REC-03",
        "name": "Yayasan Food Bank Malaysia",
        "location": "Seksyen 15, Shah Alam, Selangor",
        "lat": 3.0645,
        "lng": 101.5302,
        "capacity_kg": 800,
        "available_kg": 620,
        "cold_storage": True,
        "accepted_categories": ["Produce", "Dairy", "Meat", "Seafood", "Dry Goods"]
    },
    {
        "id": "REC-04",
        "name": "Dapur Jalanan Kuala Lumpur",
        "location": "Panggung Anniversary, KL",
        "lat": 3.1485,
        "lng": 101.6912,
        "capacity_kg": 120,
        "available_kg": 75,
        "cold_storage": False,
        "accepted_categories": ["Bakery", "Prepared Food", "Fruits"]
    }
]


def _infer_cold_storage(row: dict) -> bool:
    """Best-effort cold-chain capability when the receivers table omits the flag.

    The Supabase `receivers` table does not carry a `cold_storage` column, so it
    must be inferred. Facilities that accept chilled categories (meat, seafood,
    dairy, frozen/perishable goods) or that are full food banks are treated as
    cold-chain capable; explicit column values always win.
    """
    if row.get("cold_storage") is not None:
        return bool(row.get("cold_storage"))
    cats = row.get("accepted_categories") or []
    if isinstance(cats, str):
        cats = [cats]
    text = " ".join(str(c) for c in cats).lower()
    if any(token in text for token in ("meat", "seafood", "dairy", "frozen", "perishable")):
        return True
    return str(row.get("type") or "").lower() == "food_bank"


def _get_receivers() -> list[dict]:
    """Fetch active receivers from Supabase Cloud, falling back to local RECEIVERS."""
    supabase_url = get_supabase_url()
    supabase_key = get_supabase_key()
    if supabase_url and supabase_key:
        try:
            resp = requests.get(
                f"{supabase_url}/rest/v1/receivers?select=*&is_active=eq.true&order=receiver_id.asc",
                headers={
                    "apikey": supabase_key,
                    "Authorization": f"Bearer {supabase_key}",
                },
                timeout=3,
            )
            if resp.ok:
                rows = resp.json()
                if isinstance(rows, list) and rows:
                    normalized = []
                    for r in rows:
                        cap = float(r.get("capacity") or 200.0)
                        occ = float(r.get("current_occupancy") or 0.0)
                        cats = r.get("accepted_categories") or ["Produce", "Bakery"]
                        normalized.append({
                            "id": r.get("receiver_id"),
                            "name": r.get("name"),
                            "location": r.get("address") or "",
                            "lat": float(r.get("lat") or 3.1448),
                            "lng": float(r.get("lng") or 101.7139),
                            "capacity_kg": cap,
                            "available_kg": max(0.0, round(cap - occ, 1)),
                            "cold_storage": _infer_cold_storage(r),
                            "accepted_categories": cats if isinstance(cats, list) else [str(cats)],
                        })
                    return normalized
        except Exception:
            pass
    return RECEIVERS


@router.get("/api/receivers")
def list_receivers():
    """Returns active Klang Valley food bank receivers (Supabase Cloud with fallback)."""
    receivers = _get_receivers()
    return {"status": "success", "total": len(receivers), "receivers": receivers}


def _haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Fallback straight-line calculation in km."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2)**2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def _fetch_osrm_route(lon1: float, lat1: float, lon2: float, lat2: float) -> dict:
    """Queries public OSRM driving engine with fallback."""
    url = f"http://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson"
    try:
        resp = requests.get(url, timeout=(0.5, 1.5))
        if resp.status_code == 200:
            data = resp.json()
            if data.get("routes"):
                best = data["routes"][0]
                dist_km = round(best.get("distance", 0.0) / 1000.0, 2)
                eta_min = round(best.get("duration", 0.0) / 60.0, 1)
                geometry = best.get("geometry", {}).get("coordinates", [])
                return {
                    "distance_km": dist_km,
                    "eta_minutes": eta_min,
                    "geometry": geometry,
                    "source": "osrm_live"
                }
    except Exception:
        pass

    # Fallback to Haversine approximation
    dist_km = _haversine_distance_km(lat1, lon1, lat2, lon2)
    eta_min = round((dist_km / 35.0) * 60.0, 1)  # average 35 km/h urban speed
    return {
        "distance_km": dist_km,
        "eta_minutes": eta_min,
        "geometry": [[lon1, lat1], [lon2, lat2]],
        "source": "haversine_fallback"
    }


@router.get("/api/dispatch-route/{batch_id}")
def get_dispatch_route(batch_id: str, weather: Optional[str] = "Sunny"):
    """
    Computes complete smart dispatch logistics for a batch:
    1. Cargo weight & cold-chain specs via Person 5 ML Cargo Estimator
    2. Receiver matching based on category & cold storage availability
    3. Road driving distance & ETA via OSRM Engine
    """
    batch = get_batch_by_id(batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail=f"Batch {batch_id} not found in inventory")

    # 1. Cargo Estimation
    cargo_specs = estimate_dispatch_cargo(batch, weather=weather)

    # 2. Smart Receiver Matching
    cat = str(batch.get("category", "")).lower()
    requires_cold = cargo_specs["cold_chain_required"]
    receivers = _get_receivers()

    # Food-safety gate: expired stock must never be routed to a food bank.
    try:
        from datetime import date, datetime

        exp_raw = str(batch.get("expiryDate") or batch.get("expiry_date") or "")[:10]
        if exp_raw and (datetime.fromisoformat(exp_raw).date() - date.today()).days < 0:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"Batch {batch_id} is expired and cannot be donated. "
                    "Divert it to bio-waste disposal instead."
                ),
            )
    except HTTPException:
        raise
    except Exception:
        pass

    cargo_kg = float(cargo_specs.get("estimated_cargo_kg") or 0.0)

    def _matches_category(r):
        return any(c.lower() in cat or cat in c.lower() for c in r["accepted_categories"])

    # Cold-chain cargo may only go to a cold-storage receiver. If none matches
    # the category exactly, fall back to another cold-storage receiver — never
    # to a non-cold facility.
    pool = [r for r in receivers if r["cold_storage"]] if requires_cold else receivers
    if not pool:
        raise HTTPException(
            status_code=409,
            detail=f"No {'cold-storage ' if requires_cold else ''}receiver is currently available.",
        )

    matched_receiver = None
    for r in pool:
        if _matches_category(r) and r["available_kg"] >= cargo_kg:
            matched_receiver = r
            break

    if not matched_receiver:
        # Prefer a receiver that accepts the category, then the largest capacity.
        category_pool = [r for r in pool if _matches_category(r)] or pool
        matched_receiver = max(category_pool, key=lambda x: x["available_kg"])

    # 3. Compute OSRM Route
    route_info = _fetch_osrm_route(
        lon1=STORE_LOCATION["lng"],
        lat1=STORE_LOCATION["lat"],
        lon2=matched_receiver["lng"],
        lat2=matched_receiver["lat"]
    )

    return {
        "status": "success",
        "batch_id": batch_id,
        "product_name": batch.get("food_name"),
        "cargo_specs": cargo_specs,
        "origin": STORE_LOCATION,
        "destination": matched_receiver,
        "route": route_info
    }


@router.post("/api/dispatch")
def log_dispatch(payload: dict = Body(...)):
    """Logs a dispatch handover event and syncs to Supabase if configured."""
    import time
    from datetime import datetime, timezone

    batch_id = str(payload.get("batch_id") or "").strip()
    receiver_id = str(payload.get("receiver_id") or "").strip()
    if not batch_id:
        raise HTTPException(status_code=400, detail="batch_id is required")
    if not receiver_id:
        raise HTTPException(status_code=400, detail="receiver_id is required")

    store_id = str(payload.get("store_id") or "MY-KL-001").strip()
    status = str(payload.get("status") or "dispatched").strip()
    dispatch_id = payload.get("dispatch_id") or f"DSP-{hex(int(time.time()*1000))[2:].upper()}"
    now_iso = datetime.now(timezone.utc).isoformat()
    record = {
        "dispatch_id": dispatch_id,
        "batch_id": batch_id,
        "receiver_id": receiver_id,
        "store_id": store_id,
        "distance_km": float(payload.get("distance_km") or 5.0),
        "eta_hours": round(float(payload.get("eta_minutes") or 15) / 60.0, 2),
        "status": status,
        "created_at": now_iso
    }

    supabase_url = get_supabase_url()
    supabase_key = get_supabase_key()

    if supabase_url and supabase_key:
        try:
            headers = {
                "apikey": supabase_key,
                "Authorization": f"Bearer {supabase_key}",
                "Content-Type": "application/json",
                "Prefer": "resolution=merge-duplicates"
            }
            requests.post(
                f"{supabase_url}/rest/v1/dispatch_log",
                headers=headers,
                json=[record],
                timeout=3
            )
            event = {
                "event_id": f"EVT-{dispatch_id}",
                "batch_id": batch_id,
                "store_id": store_id,
                "event_type": "dispatched",
                "timestamp": now_iso,
                "quantity": float(payload.get("quantity") or 10),
                "metadata": {
                    "receiver_id": receiver_id,
                    "receiver_name": payload.get("receiver_name"),
                    "distance_km": payload.get("distance_km"),
                    "eta_minutes": payload.get("eta_minutes")
                }
            }
            requests.post(
                f"{supabase_url}/rest/v1/simulation_events",
                headers=headers,
                json=[event],
                timeout=3
            )
        except Exception as e:
            print(f"[Supabase Sync] dispatch notice: {e}")

    return {"status": "dispatched", "record": record}

