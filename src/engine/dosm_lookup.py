"""
DOSM PriceCatcher MYR Reference Lookup
======================================
Reads DOSM PriceCatcher cleaned data (`11_pricecatcher_cleaned.csv` or
`.parquet`) and joins `item_code` to product names via an item lookup file
when available (`lookup_item.csv`, `item.csv`, `item.parquet`, or
`product_to_dosm_item.json`).

If no item-mapping file is present yet in `data/`, all lookups return `None`
gracefully so callers never invent unverified price mappings.
"""

from __future__ import annotations

import json
import os
from typing import Any

import pandas as pd

DEFAULT_PRICE_CSV = os.path.join("data", "processed", "11_pricecatcher_cleaned.csv")
DEFAULT_PRICE_PARQUET = os.path.join("data", "processed", "11_pricecatcher_cleaned.parquet")
DEFAULT_MAPPING_JSON = os.path.join("data", "processed", "product_to_dosm_item.json")
ITEM_LOOKUP_CANDIDATES = (
    os.path.join("data", "processed", "item.parquet"),
    os.path.join("data", "processed", "item.csv"),
    os.path.join("data", "raw", "item.parquet"),
    os.path.join("data", "raw", "lookup_item.csv"),
    os.path.join("data", "raw", "lookup_item.parquet"),
)


def _load_price_medians(
    csv_path: str = DEFAULT_PRICE_CSV,
    parquet_path: str = DEFAULT_PRICE_PARQUET,
) -> dict[int, float]:
    """Compute median MYR price per `item_code` from PriceCatcher data."""
    df: pd.DataFrame | None = None
    if os.path.exists(parquet_path):
        try:
            df = pd.read_parquet(parquet_path, columns=["item_code", "price"])
        except Exception:
            df = None
    if df is None and os.path.exists(csv_path):
        df = pd.read_csv(csv_path, usecols=["item_code", "price"])
    if df is None or df.empty:
        return {}

    df = df.dropna(subset=["item_code", "price"])
    df["item_code"] = pd.to_numeric(df["item_code"], errors="coerce")
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df = df.dropna(subset=["item_code", "price"])
    medians = df.groupby(df["item_code"].astype(int))["price"].median()
    return {int(code): round(float(val), 2) for code, val in medians.items() if val > 0}


def _load_item_names(item_paths: tuple[str, ...] = ITEM_LOOKUP_CANDIDATES) -> dict[str, int]:
    """Load normalized item name -> item_code from a DOSM item lookup file."""
    for path in item_paths:
        if not os.path.exists(path):
            continue
        try:
            df = pd.read_parquet(path) if path.endswith(".parquet") else pd.read_csv(path)
        except Exception:
            continue
        if "item_code" not in df.columns:
            continue
        name_col = next((c for c in ("item", "item_name", "name", "product_name") if c in df.columns), None)
        if not name_col:
            continue
        mapping: dict[str, int] = {}
        for _, row in df[["item_code", name_col]].dropna().iterrows():
            try:
                code = int(row["item_code"])
            except (TypeError, ValueError):
                continue
            key = str(row[name_col]).strip().lower()
            if key:
                mapping[key] = code
        if mapping:
            return mapping
    return {}


def load_dosm_price_index(
    csv_path: str = DEFAULT_PRICE_CSV,
    parquet_path: str = DEFAULT_PRICE_PARQUET,
    mapping_json_path: str = DEFAULT_MAPPING_JSON,
    item_paths: tuple[str, ...] = ITEM_LOOKUP_CANDIDATES,
) -> dict[str, float]:
    """Return `{normalized_product_name: median_myr_price}` when mapping exists."""
    code_to_name: dict[str, int] = {}

    if os.path.exists(mapping_json_path):
        try:
            with open(mapping_json_path, "r", encoding="utf-8") as f:
                raw_map: dict[str, Any] = json.load(f)
            for k, v in raw_map.items():
                try:
                    code_to_name[str(k).strip().lower()] = int(v)
                except (TypeError, ValueError):
                    continue
        except Exception:
            pass

    if not code_to_name:
        code_to_name = _load_item_names(item_paths)

    if not code_to_name:
        return {}

    medians = _load_price_medians(csv_path=csv_path, parquet_path=parquet_path)
    if not medians:
        return {}

    return {
        name: medians[code]
        for name, code in code_to_name.items()
        if code in medians
    }


def get_market_price_myr(
    product_name: str | None,
    price_index: dict[str, float] | None = None,
) -> float | None:
    """Look up DOSM median MYR price for `product_name`, or None if unavailable."""
    if not product_name or not price_index:
        return None
    key = str(product_name).strip().lower()
    if key in price_index:
        return price_index[key]
    for item_name, price in price_index.items():
        if key in item_name or item_name in key:
            return price
    return None
