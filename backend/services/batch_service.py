import json
import re
import pandas as pd
import requests
from datetime import datetime, timezone
from pathlib import Path

from backend.config import get_supabase_url, get_supabase_key

ROOT = Path(__file__).resolve().parents[2]
INVENTORY_MASTER_PATH = ROOT / "data" / "processed" / "inventory_master.csv"
INVENTORY_MASTER_JSON = ROOT / "data" / "processed" / "inventory_master.json"


RISK_TIER_MAP = {"HIGH": "high", "MODERATE": "med", "LOW": "low"}
RISK_LABEL_MAP = {"HIGH": "High Risk", "MODERATE": "Moderate Risk", "LOW": "Low Risk"}


def _supabase_headers() -> tuple[str, dict[str, str]] | tuple[None, None]:
    url = get_supabase_url()
    key = get_supabase_key()
    if not (url and key):
        return None, None
    return url, {
        "apikey": key,
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }


def _to_iso_date(value, fallback_days: int = 0) -> str:
    """Normalise YYYY-MM-DD / ISO timestamps / human dates to a local calendar date.

    Never uses UTC conversion, which would shift dates by one day in UTC+8.
    """
    from datetime import date, datetime, timedelta

    if value:
        raw = str(value).strip()
        try:
            if "T" in raw:
                return datetime.fromisoformat(raw.replace("Z", "+00:00")).date().isoformat()
            if len(raw) >= 10 and raw[4] == "-" and raw[7] == "-":
                return date.fromisoformat(raw[:10]).isoformat()
            for fmt in ("%b %d, %Y", "%B %d, %Y", "%d %b %Y", "%d/%m/%Y"):
                try:
                    return datetime.strptime(raw, fmt).date().isoformat()
                except ValueError:
                    continue
            return datetime.fromisoformat(raw).date().isoformat()
        except Exception:
            pass
    return (date.today() + timedelta(days=fallback_days)).isoformat()


def _days_from_expiry(value, fallback: int = 5) -> int:
    """Return calendar days from today to an expiry date (negative = expired)."""
    from datetime import date

    if not value:
        return fallback
    try:
        return (date.fromisoformat(_to_iso_date(value)) - date.today()).days
    except Exception:
        return fallback


def _row_to_supabase(row: dict) -> dict:
    """Convert an internal batch dict into the Supabase `batches` table schema."""
    expiry_iso = _to_iso_date(row.get("expiry_date"), fallback_days=5)
    date_in_iso = _to_iso_date(row.get("date_received"), fallback_days=-7)
    # Always derive DTE from the actual expiry date so the cloud table never
    # drifts out of sync with the local inventory snapshot.
    dte = _days_from_expiry(expiry_iso, fallback=int(row.get("days_to_expiry") or 5))
    qty = float(row.get("quantity") or 0.0)
    price = float(row.get("unit_price_myr") or 5.0)
    if dte < 0:
        risk_label, route, discount_frac, channel = "HIGH", "Disposal", 0.0, "waste_compost"
    elif dte <= 1:
        risk_label, route, discount_frac, channel = "HIGH", "Donation", 1.0, "closed_ngo"
    elif dte <= 3:
        risk_label, route, discount_frac, channel = "MODERATE", "Dynamic Markdown", (0.25 if dte == 2 else 0.15), "retail"
    else:
        risk_label, route, discount_frac, channel = "LOW", "Normal Sale", 0.0, "retail"

    # Supabase `batches.discount_percent` is NUMERIC(5,2): store 0.00–100.00
    # matching rule_engine.py, lots_routed.csv, and upload_batches.py.
    discount_pct = round(discount_frac * 100.0, 2)
    discounted_price = round(price * (1.0 - discount_frac), 2) if discount_frac > 0 else round(price, 2)
    expected_value = 0.0 if route in ("Donation", "Disposal") else round(qty * discounted_price, 2)
    lot_id = str(row.get("lot_id") or row.get("batch_id") or "LOT-1000")
    digits = re.sub(r"\D", "", lot_id) or "1000"

    return {
        "batch_id": lot_id,
        "product_id": row.get("product_id") or f"PRD-{digits}",
        "product_name": row.get("product_name") or "Fresh Produce",
        "category": row.get("category") or "Produce",
        "canonical_category": row.get("canonical_category") or row.get("category") or "Produce",
        "quantity": qty,
        "uom": row.get("uom") or "units",
        "expiry_date": expiry_iso,
        "date_received": date_in_iso,
        "shelf_life_days": int(row.get("shelf_life_days") or max(1, dte + 7)),
        "days_to_expiry": dte,
        "turnover_ratio": float(row.get("turnover_ratio") or 1.5),
        "stock_pressure": float(row.get("stock_pressure") or 1.0),
        "reorder_level": int(row.get("reorder_level") or 15),
        "unit_price_myr": price,
        "store_id": row.get("store_id") or "MY-KL-001",
        "risk_label": row.get("risk_label") or risk_label,
        "recommended_route": row.get("recommended_route") or route,
        "discount_percent": discount_pct,
        "discounted_price_myr": discounted_price,
        "expected_value_myr": expected_value,
        "channel": row.get("channel") or channel,
        "moral_hazard_flag": bool(row.get("moral_hazard_flag", False)),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def _sync_batch_to_supabase(action: str, payload) -> bool:
    """Best-effort write sync to Supabase `batches` (non-blocking on offline dev)."""
    url, headers = _supabase_headers()
    if not (url and headers):
        return False
    try:
        if action == "UPSERT":
            resp = requests.post(
                f"{url}/rest/v1/batches",
                headers={**headers, "Prefer": "resolution=merge-duplicates"},
                json=[payload],
                timeout=3,
            )
            return resp.ok
        elif action == "PATCH":
            data = dict(payload)
            batch_id = data.pop("batch_id", None)
            if not batch_id:
                return False
            resp = requests.patch(
                f"{url}/rest/v1/batches?batch_id=eq.{batch_id}",
                headers={**headers, "Prefer": "return=representation"},
                json=data,
                timeout=3,
            )
            return resp.ok and bool(resp.json())
        elif action == "DELETE":
            resp = requests.delete(
                f"{url}/rest/v1/batches?batch_id=eq.{payload}",
                headers={**headers, "Prefer": "return=representation"},
                timeout=3,
            )
            return resp.ok and bool(resp.json())
    except Exception as exc:
        print(f"[Supabase Sync] batches notice: {exc}")
    return False


def _fetch_supabase_batch_raw(batch_id: str) -> dict | None:
    """Fetch raw batch row from Supabase `batches` by batch_id, or None."""
    url, headers = _supabase_headers()
    if not (url and headers):
        return None
    try:
        resp = requests.get(
            f"{url}/rest/v1/batches?select=*&batch_id=eq.{batch_id}&limit=1",
            headers=headers,
            timeout=3,
        )
        if resp.ok:
            rows = resp.json()
            if isinstance(rows, list) and rows:
                row = dict(rows[0])
                row["lot_id"] = row.get("batch_id")
                return row
    except Exception:
        pass
    return None


def _sync_csv_mutation(action: str, batch_id: str, target: dict | None = None) -> None:
    """Keep inventory_master.csv aligned on update/delete (best-effort if locked)."""
    if not INVENTORY_MASTER_PATH.exists():
        return
    try:
        df = pd.read_csv(INVENTORY_MASTER_PATH)
        if "lot_id" not in df.columns:
            return
        changed = False
        if action == "DELETE":
            before = len(df)
            df = df[df["lot_id"].astype(str) != str(batch_id)]
            changed = len(df) < before
        elif action == "UPDATE" and target is not None:
            mask = df["lot_id"].astype(str) == str(batch_id)
            if mask.any():
                idx = df.index[mask][0]
                for k, v in target.items():
                    if k in df.columns:
                        df.at[idx, k] = v
                changed = True
        if changed:
            df.to_csv(INVENTORY_MASTER_PATH, index=False, lineterminator="\n")
    except (PermissionError, Exception):
        pass


def _ml_risk(record: dict) -> dict | None:
    """Run Person 1's XGBoost spoilage model for one inventory record.

    Returns the prediction dict, or None when the model is unavailable
    (missing dependency / pkl) — callers then fall back to the DTE heuristic.
    Shelf-stable dry goods (Grains & Pulses, Oils & Fats, etc.) are scored by
    the shelf-stable policy inside predict_spoilage_risk, not by the model.
    """
    try:
        from src.ml.spoilage import predict_spoilage_risk, _calendar_features
        dte = float(record.get("days_to_expiry", 5) or 5)
        dow, weekend, month = _calendar_features(record)
        return predict_spoilage_risk({
            "days_until_expiry": dte,
            "shelf_life_days": float(record.get("shelf_life_days") or max(1, dte + 7)),
            "initial_quantity": float(record.get("quantity", 0) or 0),
            "base_price": float(record.get("unit_price_myr", 5.0) or 5.0),
            "daily_demand": max(1.0, float(record.get("reorder_quantity", 10) or 10) / 7),
            "stock_pressure": float(record.get("stock_pressure") or 1.0),
            # ISSUE-06: calendar features + promo flag now sent with every call
            "day_of_week": dow,
            "is_weekend": weekend,
            "month": month,
            "is_promoted": int(record.get("is_promoted") or 0),
            "category": str(record.get("category") or "Produce"),
        })
    except Exception:
        return None


def _format_batch_record(record: dict) -> dict:
    """Format an inventory record dict into the standardized batch response shape."""
    exp_str = str(record.get("expiry_date") or record.get("expiryDate") or "")
    dte = 5
    if exp_str:
        try:
            from datetime import date, datetime
            if "T" in exp_str:
                exp_dt = datetime.fromisoformat(exp_str.split("T")[0]).date()
            else:
                exp_dt = datetime.strptime(exp_str[:10], "%Y-%m-%d").date()
            dte = (exp_dt - date.today()).days
        except Exception:
            try:
                dte = int(record.get("days_to_expiry", 5))
            except (ValueError, TypeError):
                dte = 5
    else:
        try:
            dte = int(record.get("days_to_expiry", 5))
        except (ValueError, TypeError):
            dte = 5

    if dte < 0:
        status = "Expired"
        risk_tier = "expired"
        risk_label = "Expired"
        risk_score = None
        risk_source = "calendar_expired"
    else:
        status = "Near Expiry" if dte <= 2 else "Available"

        # Risk priority: Person 1's XGBoost model (or shelf-stable policy) →
        # stored risk_label → DTE heuristic.
        pred = _ml_risk(record)
        if pred and pred.get("label"):
            lbl = str(pred["label"]).upper()
            risk_tier = RISK_TIER_MAP.get(lbl, "low")
            risk_label = RISK_LABEL_MAP.get(lbl, "Low Risk")
            risk_score = pred.get("score")
            risk_source = pred.get("source", "ml_xgboost")
        else:
            risk_tier = str(record.get("risk_tier") or ("high" if dte <= 2 else "med" if dte <= 5 else "low")).lower()
            risk_label = str(record.get("risk_label") or ("High Risk" if dte <= 2 else "Moderate Risk" if dte <= 5 else "Low Risk"))
            risk_score = None
            risk_source = "dte_fallback"

    qty = float(record.get("quantity", 0.0) or 0.0)
    price = float(record.get("unit_price_myr", 5.0) or 5.0)
    cost = float(record.get("cost_price_myr", price * 0.70) or (price * 0.70))
    uom = str(record.get("uom", "units") or "units")
    prod_name = str(record.get("product_name", record.get("food_name", "Unknown")))
    lot_id = str(record.get("lot_id", record.get("batch_id", "N/A")))
    date_in = str(record.get("date_received", record.get("dateIn", "")))
    expiry = str(record.get("expiry_date", record.get("expiryDate", "")))
    reorder = int(record.get("reorder_level", 15) or 15)
    reorder_qty = int(record.get("reorder_quantity", 20) or 20)
    is_promo = int(record.get("is_promoted", record.get("isPromoted", 0)) or 0)
    turnover = float(record.get("turnover_ratio", 2.0) or 2.0)
    pressure = float(record.get("stock_pressure", 1.0) or 1.0)

    return {
        "batch_id": lot_id,
        "food_name": prod_name,
        "quantity": qty,
        "unit": uom,
        "status": status,
        "category": str(record.get("category", "Produce")),
        "unit_price_myr": price,
        "days_to_expiry": dte,
        "risk_tier": risk_tier,
        "risk_label": risk_label,
        "risk_score": risk_score,
        "risk_source": risk_source,
        "shelf_life_days": float(record.get("shelf_life_days") or max(1, dte + 7)),
        "turnover_ratio": turnover,
        "stock_pressure": pressure,
        # Frontend-compatible aliases
        "id": lot_id,
        "product": prod_name,
        "stockQty": qty,
        "qty": f"{qty} {uom}",
        "uom": uom,
        "sellPrice": f"RM {price:.2f}/{uom}",
        "costPrice": f"RM {cost:.2f}/{uom}",
        "unitPrice": price,
        "expiryDate": expiry,
        "dateIn": date_in,
        "dteNum": dte,
        "dte": "1 day" if dte == 1 else f"{dte} days",
        "risk": risk_label,
        "riskType": risk_tier,
        "reorderLevel": reorder,
        "reorderQuantity": reorder_qty,
        "isPromoted": is_promo,
        "supplier": str(record.get("supplier_name", record.get("supplier", "Direct Procurement")))
    }


def get_batch_by_id(batch_id: str) -> dict | None:
    """Retrieve a single batch record by lot_id / batch_id (Supabase first, local fallback)."""
    url, headers = _supabase_headers()
    if url and headers:
        try:
            resp = requests.get(
                f"{url}/rest/v1/batches?select=*&batch_id=eq.{batch_id}&limit=1",
                headers=headers,
                timeout=3,
            )
            if resp.ok:
                rows = resp.json()
                if isinstance(rows, list) and rows:
                    row = dict(rows[0])
                    row["lot_id"] = row.get("batch_id")
                    return _format_batch_record(row)
        except Exception:
            pass

    if INVENTORY_MASTER_JSON.exists():
        try:
            with open(INVENTORY_MASTER_JSON, "r", encoding="utf-8") as f:
                records = json.load(f)
            for r in records:
                if str(r.get("lot_id")) == str(batch_id):
                    return _format_batch_record(r)
        except Exception:
            pass

    if INVENTORY_MASTER_PATH.exists():
        try:
            df = pd.read_csv(INVENTORY_MASTER_PATH)
            matches = df[df["lot_id"] == batch_id]
            if not matches.empty:
                return _format_batch_record(matches.iloc[0].to_dict())
        except Exception:
            pass

    return None


def get_batches():
    # Prefer live Supabase `batches` table when configured, falling back to local JSON/CSV
    url, headers = _supabase_headers()
    if url and headers:
        try:
            resp = requests.get(
                f"{url}/rest/v1/batches?select=*&quantity=gt.0&order=days_to_expiry.asc&limit=200",
                headers=headers,
                timeout=4,
            )
            if resp.ok:
                rows = resp.json()
                if isinstance(rows, list) and rows:
                    formatted = []
                    for row in rows:
                        r = dict(row)
                        r["lot_id"] = r.get("batch_id")
                        formatted.append(_format_batch_record(r))
                    return {
                        "status": "success",
                        "is_mock_data": False,
                        "source": "supabase_cloud",
                        "total_batches": len(formatted),
                        "batches": formatted,
                    }
        except Exception:
            pass

    # Prefer reading json if available, with csv fallback
    if INVENTORY_MASTER_JSON.exists():
        try:
            with open(INVENTORY_MASTER_JSON, "r", encoding="utf-8") as f:
                records = json.load(f)
            batches = [_format_batch_record(row) for row in records[:100]]
            return {
                "status": "success",
                "is_mock_data": False,
                "source": "local_master_fallback",
                "total_batches": len(batches),
                "batches": batches
            }
        except Exception:
            pass

    if not INVENTORY_MASTER_PATH.exists():
        return {
            "status": "error",
            "message": "inventory_master.csv not found",
            "total_batches": 0,
            "batches": []
        }

    df = pd.read_csv(INVENTORY_MASTER_PATH)
    batches = [_format_batch_record(row) for row in df.head(100).to_dict(orient="records")]

    return {
        "status": "success",
        "is_mock_data": False,
        "source": "local_master_fallback",
        "total_batches": len(batches),
        "batches": batches
    }


def save_batch_to_csv(batch_data: dict):
    lot_id = str(batch_data.get("id") or f"LOT-{1000}")
    product = str(batch_data.get("product") or "Unknown")
    category = str(batch_data.get("category") or "Produce")
    quantity = float(batch_data.get("stockQty") or 25.0)
    unit_price = float(batch_data.get("unitPrice") or 8.5)
    cost_price = round(unit_price * 0.70, 2)
    reorder = int(batch_data.get("reorderLevel") or 15)
    turnover = float(batch_data.get("turnoverRatio") or 2.2)
    expiry = _to_iso_date(batch_data.get("expiryDate"), fallback_days=5)
    date_in = _to_iso_date(batch_data.get("dateIn"), fallback_days=-7)
    dte = _days_from_expiry(expiry, fallback=int(batch_data.get("dteNum") or 5))
    try:
        from datetime import date
        shelf_life = max(1, (date.fromisoformat(expiry) - date.fromisoformat(date_in)).days)
    except Exception:
        shelf_life = max(1, dte + 7)
    uom = str(batch_data.get("unit") or ("kg" if category in ["Produce", "Seafood"] else "pack"))

    # ML-powered Spoilage Risk Prediction (Person 1 Model Integration)
    try:
        from src.ml.spoilage import predict_spoilage_risk, _calendar_features
        dow, weekend, month = _calendar_features({"date_received": date_in})
        lot_feature_input = {
            "days_until_expiry": dte,
            "shelf_life_days": shelf_life,
            "Stock_Quantity": quantity,
            "Sales_Volume": turnover,
            "Unit_Price": unit_price,
            "Category": category,
            "turnover_ratio": turnover,
            "stock_pressure": round(quantity / (reorder + 1), 2),
            # ISSUE-06: full 19-feature schema (calendar + promotion)
            "day_of_week": dow,
            "is_weekend": weekend,
            "month": month,
            "is_promoted": int(batch_data.get("isPromoted") or batch_data.get("is_promoted") or 0),
        }
        pred = predict_spoilage_risk(lot_feature_input)
        raw_label = str(pred.get("label", "LOW")).upper()
        if raw_label == "HIGH":
            risk_tier = "high"
            risk_label = "High Risk"
        elif raw_label == "MODERATE":
            risk_tier = "med"
            risk_label = "Moderate Risk"
        else:
            risk_tier = "low"
            risk_label = "Low Risk"
    except Exception:
        # Fallback heuristic
        risk_tier = "high" if dte <= 2 else "med" if dte <= 5 else "low"
        risk_label = "High Risk" if dte <= 2 else "Moderate Risk" if dte <= 5 else "Low Risk"

    new_row = {
        "lot_id": lot_id,
        "product_name": product,
        "category": category,
        "quantity": quantity,
        "uom": uom,
        "unit_price_myr": f"{unit_price:.2f}",
        "cost_price_myr": f"{cost_price:.2f}",
        "expiry_date": expiry,
        "days_to_expiry": dte,
        "shelf_life_days": shelf_life,
        "date_received": date_in,
        "is_promoted": int(batch_data.get("isPromoted") or batch_data.get("is_promoted") or 0),
        "reorder_level": reorder,
        "reorder_quantity": max(15, int(quantity * 0.8)),
        "turnover_ratio": f"{turnover:.2f}",
        "stock_pressure": f"{round(quantity / (reorder + 1), 2):.2f}",
        "risk_tier": risk_tier,
        "risk_label": risk_label,
        "supplier_name": str(batch_data.get("supplier") or "Direct Procurement"),
        "warehouse_location": str(batch_data.get("warehouseLocation") or "Aisle 1 - General Display"),
        "store_id": "MY-KL-001",
        "status": "Active"
    }

    # 1. Update JSON master
    try:
        records = []
        if INVENTORY_MASTER_JSON.exists():
            with open(INVENTORY_MASTER_JSON, "r", encoding="utf-8") as f:
                records = json.load(f)
        # Upsert
        found = False
        for i, r in enumerate(records):
            if r.get("lot_id") == lot_id:
                records[i] = new_row
                found = True
                break
        if not found:
            records.insert(0, new_row)
        with open(INVENTORY_MASTER_JSON, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2)
    except Exception:
        pass

    # 2. Update CSV master (handles case if CSV is open in Excel)
    csv_saved = False
    try:
        df = pd.read_csv(INVENTORY_MASTER_PATH)
        if lot_id in df["lot_id"].values:
            idx = df.index[df["lot_id"] == lot_id][0]
            for k, v in new_row.items():
                df.at[idx, k] = v
        else:
            new_df = pd.DataFrame([new_row])
            df = pd.concat([new_df, df], ignore_index=True)
        df.to_csv(INVENTORY_MASTER_PATH, index=False)
        csv_saved = True
    except PermissionError:
        # File is locked in Excel, stored in JSON master
        pass
    except Exception:
        pass

    _sync_batch_to_supabase("UPSERT", _row_to_supabase(new_row))

    return {
        "status": "success",
        "message": f"Batch {lot_id} successfully persisted to master inventory",
        "csv_updated": csv_saved,
        "batch": new_row
    }


def _apply_batch_updates(target: dict, updates: dict) -> dict:
    """Apply incoming API update fields onto a batch dict in-place and return Supabase PATCH fields."""
    if "quantity" in updates:
        target["quantity"] = float(updates["quantity"])
    if "stockQty" in updates:
        target["quantity"] = float(updates["stockQty"])
    if "unit_price_myr" in updates or "unitPrice" in updates or "sellPrice" in updates:
        p = updates.get("unit_price_myr") or updates.get("unitPrice") or updates.get("sellPrice")
        try:
            val = float(str(p).replace("RM", "").replace("/kg", "").replace("/unit", "").strip())
            target["unit_price_myr"] = f"{val:.2f}"
        except Exception:
            pass
    if "expiry_date" in updates or "expiryDate" in updates:
        target["expiry_date"] = updates.get("expiry_date") or updates.get("expiryDate")
    if "days_to_expiry" in updates or "dteNum" in updates:
        target["days_to_expiry"] = int(updates.get("days_to_expiry") or updates.get("dteNum") or 5)
    if "reorder_level" in updates or "reorderLevel" in updates:
        target["reorder_level"] = int(updates.get("reorder_level") or updates.get("reorderLevel") or 15)
    if "product_name" in updates or "product" in updates:
        target["product_name"] = updates.get("product_name") or updates.get("product")
    if "category" in updates:
        target["category"] = updates.get("category")
    if "status" in updates:
        target["status"] = updates.get("status")

    sb_updates = {
        "quantity": float(target.get("quantity") or 0.0),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if "unit_price_myr" in target:
        sb_updates["unit_price_myr"] = float(target["unit_price_myr"])
    if "expiry_date" in target:
        sb_updates["expiry_date"] = str(target["expiry_date"])[:10]
    if "days_to_expiry" in target:
        sb_updates["days_to_expiry"] = int(target["days_to_expiry"])
    if "reorder_level" in target:
        sb_updates["reorder_level"] = int(target["reorder_level"])
    if "product_name" in target:
        sb_updates["product_name"] = target["product_name"]
    if "category" in target:
        sb_updates["category"] = target["category"]
        sb_updates["canonical_category"] = target["category"]
    return sb_updates


def update_batch(batch_id: str, updates: dict) -> dict | None:
    """Updates an existing batch in inventory_master.json/CSV and/or Supabase."""
    records = []
    if INVENTORY_MASTER_JSON.exists():
        try:
            with open(INVENTORY_MASTER_JSON, "r", encoding="utf-8") as f:
                records = json.load(f)
        except Exception:
            records = []

    idx = next((i for i, r in enumerate(records) if str(r.get("lot_id")) == str(batch_id)), -1)
    if idx < 0:
        remote = _fetch_supabase_batch_raw(batch_id)
        if not remote:
            return None
        sb_updates = _apply_batch_updates(remote, updates)
        if float(remote.get("quantity", 0)) <= 0:
            _sync_batch_to_supabase("DELETE", batch_id)
            return {"status": "deleted", "lot_id": batch_id}
        sb_updates["batch_id"] = batch_id
        _sync_batch_to_supabase("PATCH", sb_updates)
        return {"status": "updated", "lot_id": batch_id, "batch": _format_batch_record(remote)}

    target = records[idx]
    sb_updates = _apply_batch_updates(target, updates)

    # If quantity <= 0, remove
    if float(target.get("quantity", 0)) <= 0:
        records.pop(idx)
        with open(INVENTORY_MASTER_JSON, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2)
        _sync_csv_mutation("DELETE", batch_id)
        _sync_batch_to_supabase("DELETE", batch_id)
        return {"status": "deleted", "lot_id": batch_id}

    with open(INVENTORY_MASTER_JSON, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)
    _sync_csv_mutation("UPDATE", batch_id, target)

    sb_updates["batch_id"] = batch_id
    _sync_batch_to_supabase("PATCH", sb_updates)

    return {"status": "updated", "lot_id": batch_id, "batch": _format_batch_record(target)}


def delete_batch(batch_id: str) -> dict | None:
    """Deletes a batch by ID from inventory_master.json/CSV and Supabase."""
    deleted_remote = _sync_batch_to_supabase("DELETE", batch_id)
    deleted_local = False
    if INVENTORY_MASTER_JSON.exists():
        try:
            with open(INVENTORY_MASTER_JSON, "r", encoding="utf-8") as f:
                records = json.load(f)
            before = len(records)
            records = [r for r in records if str(r.get("lot_id")) != str(batch_id)]
            if len(records) < before:
                with open(INVENTORY_MASTER_JSON, "w", encoding="utf-8") as f:
                    json.dump(records, f, indent=2)
                deleted_local = True
        except Exception:
            pass
    _sync_csv_mutation("DELETE", batch_id)
    if deleted_local or deleted_remote:
        return {"status": "deleted", "lot_id": batch_id}
    return None


def predict_live_spoilage(batch_data: dict) -> dict:
    """Computes live ML spoilage risk on arbitrary form data (Add/Edit modals)."""
    from datetime import date, datetime
    today = date.today()

    exp_str = batch_data.get("expiryDate") or batch_data.get("expiry_date")
    in_str = batch_data.get("dateIn") or batch_data.get("date_received")

    def parse_d(s):
        if not s:
            return None
        s = str(s).strip()
        for fmt in ("%Y-%m-%d", "%b %d, %Y", "%B %d, %Y"):
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                pass
        return None

    exp_d = parse_d(exp_str)
    in_d = parse_d(in_str) or today

    if exp_d:
        dte = (exp_d - today).days
        shelf_life = max(1, (exp_d - in_d).days)
    else:
        dte = int(batch_data.get("days_to_expiry") or batch_data.get("dteNum") or 7)
        shelf_life = max(1, dte + 7)

    qty = float(batch_data.get("stockQty") or batch_data.get("quantity") or 10)
    price = float(batch_data.get("unitPrice") or batch_data.get("unit_price_myr") or 5.0)
    reorder = float(batch_data.get("reorderLevel") or batch_data.get("reorder_level") or 15)
    rq = max(reorder, round(qty * 0.8))
    turnover = float(batch_data.get("turnoverRatio") or batch_data.get("turnover_ratio") or round(qty / max(1.0, rq), 2))
    is_promoted = int(bool(batch_data.get("isPromoted") or batch_data.get("is_promoted") or False))
    category = str(batch_data.get("category") or "Produce")

    pred = None
    try:
        from src.ml.spoilage import predict_spoilage_risk, _calendar_features
        dow, weekend, month = _calendar_features({"date_received": in_d.strftime("%Y-%m-%d")})
        lot_input = {
            "days_until_expiry": dte,
            "shelf_life_days": shelf_life,
            "initial_quantity": qty,
            "base_price": price,
            "daily_demand": max(1.0, rq / 7.0),
            "stock_pressure": round(qty / (reorder + 1), 2),
            "day_of_week": dow,
            "is_weekend": weekend,
            "month": month,
            "is_promoted": is_promoted,
            "category": category,
            "turnover_ratio": turnover
        }
        pred = predict_spoilage_risk(lot_input)
    except Exception:
        pass

    raw_label = (pred.get("label") if pred else None) or ("HIGH" if dte <= 2 else "MODERATE" if dte <= 5 else "LOW")
    risk_tier = RISK_TIER_MAP.get(raw_label.upper(), "low")
    risk_label = RISK_LABEL_MAP.get(raw_label.upper(), "Low Risk")
    score = pred.get("score") if pred else (0.90 if dte <= 2 else 0.75 if dte <= 5 else 0.95)

    return {
        "ok": True,
        "dte": f"{dte} days" if dte != 1 else "1 day",
        "dteNum": dte,
        "shelf_life_days": shelf_life,
        "risk": risk_label,
        "riskType": risk_tier,
        "score": score,
        "raw_label": raw_label,
        "probabilities": pred.get("probabilities") if pred else None,
        "source": "ml_xgboost" if pred else "heuristic_dte"
    }

