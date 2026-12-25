# Person 4 Fixing Plan — Post-Audit & Regression Ranking

> **Last Rechecked:** 2026-12-19 (after commit `dc9409f`, `"fix bug"`)  
> **Scope:** All **Person 4** deliverables (`src/engine/`, `src/ingest/`, `database/`, `tests/test_rule_engine.py`, `.env`) and their integration points across `backend/`, `frontend/`, and `scripts/`.  
> **Reference Spec:** [`docs/PEMBAGIAN_TUGAS.md`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/docs/PEMBAGIAN_TUGAS.md)

Issues below are ranked strictly by **importance / severity** (from #1 Critical Regression down to #8 Phase 2 Upgrade).

---

## Priority Ranking Summary

| Rank | ID | Status | Priority | Area | Problem Summary | Affected Files |
|---|---|---|---|---|---|---|
| **1** | **P4-REG-01** | ✅ Fixed | 🔴 Critical | Data Integrity / Schema | **`discount_percent` scale split (`0–1` fraction vs `0–100` percentage)** re-introduced by `dc9409f` | `backend/services/batch_service.py`, `frontend/vite.config.js`, `scripts/seed_supabase_batches.js`, `database/schema.sql`, `src/ingest/upload_batches.py`, `backend/routers/recommend.py` |
| **2** | **P4-REG-02** | ✅ Fixed | 🔴 Critical | Data Loss / Rule Bypass | **`seed_supabase_batches.js` deletes ~931 of 990 Supabase batches** and uses naive DTE-only rules | `scripts/seed_supabase_batches.js`, `data/processed/inventory_master.json`, `src/engine/rule_engine.py`, `src/ingest/upload_batches.py` |
| **3** | **P4-SYNC-01** | ✅ Fixed | 🟠 High | Local vs Cloud Sync | **`update_batch` / `delete_batch` only mutate 59-row `inventory_master.json`**, ignoring 990-row `lots_routed` IDs & `inventory_master.csv` | `backend/services/batch_service.py`, `data/processed/inventory_master.json`, `data/processed/inventory_master.csv` |
| **4** | **P4-SYNC-02** | ✅ Fixed | 🟠 High | Demo Dates / Dispatch | **`lots_routed.csv` holds expired `2026-10-31` dates**, while `refresh_demo_dates.js` only updates `inventory_master` (expired lots trigger HTTP `409` on dispatch) | `data/processed/lots_routed.csv`, `scripts/refresh_demo_dates.js`, `backend/routers/dispatch.py`, `src/ingest/upload_batches.py` |
| **5** | **P4-ING-01** | ✅ Fixed | 🟡 Medium | Bulk Ingestion & Defaults | **No bulk loader for `dispatch_log` / `cluster_results`**; live dispatch hardcodes `MY-KL-001` and falls back to `REC-01` | `src/ingest/upload_batches.py`, `backend/routers/dispatch.py`, `database/schema.sql` |
| **6** | **P4-RE-04** | ✅ Code Ready *(needs `item` map)* | 🟡 Medium | DOSM PriceCatcher | **Missing DOSM MYR market reference price lookup** (`market_price_myr` always `None` in `upload_batches.py`) | `src/engine/dosm_lookup.py`, `src/ingest/upload_batches.py`, `src/engine/rule_engine.py` |
| **7** | **P4-DB-05** | ✅ Fixed | 🟡 Medium | Documentation Drift | **`database/README.md` is stale** (wrong Supabase ref, old `receivers` column names, missing tables/routes, broken local `d:/hahaha/...` paths) | `database/README.md` |
| **8** | **P4-RE-05** | ⏳ Pending | 🔵 Phase 2 | Upgrade Scope | **ReFED 10-destination surplus pathways** not yet implemented in `rule_engine.py` | `src/engine/rule_engine.py`, `docs/PEMBAGIAN_TUGAS.md` |

---

## Detailed Issues & Recommended Fixes (Ranked)

### Rank 1 · P4-REG-01 (🔴 Critical) — `discount_percent` Unit Split (`0–1` Fraction vs `0–100` Percentage)

* **What broke:** In commit `dc9409f`, three Supabase sync writers were changed to send **`0.0000–1.0000` fractions** (`0.15`, `0.25`, `1.0`) under the assumption that `batches.discount_percent` is `NUMERIC(5, 4)`:
  * [`backend/services/batch_service.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/services/batch_service.py#L77-L89) (`_row_to_supabase`: `discount_pct = round(discount_frac, 4)`)
  * [`frontend/vite.config.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/vite.config.js#L434-L437) (`rowToSupabase`: `parseFloat(discountFraction.toFixed(4))`)
  * [`scripts/seed_supabase_batches.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/scripts/seed_supabase_batches.js#L88) (`Math.round(discountFrac * 10000) / 10000`)
* **Conflict with the rest of Person 4:**
  * [`database/schema.sql`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/schema.sql#L57) and [`database/migrate_person4_critical.sql`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/migrate_person4_critical.sql#L12-L16) define `discount_percent NUMERIC(5, 2) DEFAULT 0.00`.
  * [`data/processed/lots_routed.csv`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/data/processed/lots_routed.csv) (`[15.0, 25.0, 100.0]`), [`src/ingest/upload_batches.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/ingest/upload_batches.py#L151), [`backend/routers/recommend.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/routers/recommend.py#L56), and `/api/recommend` in [`frontend/vite.config.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/vite.config.js#L1465) all output **`0–100`** percentages.
* **Why it is #1:** Both pipelines write into the exact same `batches.discount_percent` column with incompatible scales (`100.0` vs `1.0` for 100% donation). On a `NUMERIC(5, 2)` DB, synced batches appear as `1%` or `0.25%`; on an unmigrated `NUMERIC(5, 4)` DB, `upload_batches.py` fails with numeric overflow.
* **Fix:**
  1. Ensure [`database/migrate_person4_critical.sql`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/migrate_person4_critical.sql) (`NUMERIC(5, 2)`) is applied in the live Supabase project.
  2. Standardize all writers (`_row_to_supabase` in `batch_service.py`, `rowToSupabase` in `vite.config.js`, and `seed_supabase_batches.js`) to send `0.00–100.00` (`round(discount_frac * 100.0, 2)`), matching `rule_engine.py` and `upload_batches.py`.

---

### Rank 2 · P4-REG-02 (🔴 Critical) — `seed_supabase_batches.js` Wipes 990-Row `batches` Table & Bypasses Rule Engine

* **What broke:**
  * [`scripts/seed_supabase_batches.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/scripts/seed_supabase_batches.js#L135-L143) loads [`data/processed/inventory_master.json`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/data/processed/inventory_master.json) (**59 rows**) and executes a `DELETE` in Supabase for every `batch_id` not present in those 59 rows (`stale = existing.filter(id => !localIds.has(id))`). Running it deletes ~931 of the 990 batches uploaded by `upload_batches.py`.
  * It also assigns `recommended_route`, `risk_label`, and `discount_percent` using a simplified DTE-only `if/else`, ignoring [`src/engine/rule_engine.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/engine/rule_engine.py) (ML early-warning override and 30% donation quota cap).
* **Fix:**
  1. Remove the destructive `DELETE` of rows outside `inventory_master.json` (or gate it behind an explicit `--prune` flag).
  2. Route seeded records through `rule_engine.py` / `/api/recommend` (or use `src/ingest/upload_batches.py` as the single canonical bulk uploader for `batches`).

---

### Rank 3 · P4-SYNC-01 (🟠 High) — 59-Row Local JSON vs 990-Row Supabase CRUD Mismatch

* **Where:** [`backend/services/batch_service.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/services/batch_service.py#L518-L608) (`update_batch`, `delete_batch`)
* **Problem:** `update_batch()` and `delete_batch()` look up batches only in `data/processed/inventory_master.json` (**59 rows**). If a batch exists in Supabase (`batches` from the 990-row `lots_routed.csv` upload) but is absent from `inventory_master.json`, both functions return `None` locally instead of updating/deleting Supabase. Additionally, neither function updates `inventory_master.csv`.
* **Fix:** Fall back to Supabase `PATCH` / `DELETE` (and read from `lots_routed.csv` or Supabase when missing in `inventory_master.json`), and keep `inventory_master.csv` in sync or deprecate duplicate CSV writes.

---

### Rank 4 · P4-SYNC-02 (🟠 High) — Stale `2026-10-31` Dates in `lots_routed.csv` Trigger Dispatch `409`

* **Where:** [`data/processed/lots_routed.csv`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/data/processed/lots_routed.csv), [`scripts/refresh_demo_dates.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/scripts/refresh_demo_dates.js), [`backend/routers/dispatch.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/routers/dispatch.py#L204-L215)
* **Problem:** `refresh_demo_dates.js` only shifts expiry dates inside `inventory_master.json` and `inventory_master.csv`. Meanwhile, `lots_routed.csv` (990 rows, uploaded by `upload_batches.py`) still carries `expiry_date = 2026-10-31`. Because `get_dispatch_route()` blocks expired batches (`expiry_date < today`) with HTTP `409`, any unrefreshed batches in Supabase are treated as expired and blocked from donation dispatch.
* **Fix:** Decide one canonical demo-date strategy — either run `evaluate_inventory.py` + `upload_batches.py` after refreshing canonical dates, or extend demo date refreshing to the routed/uploaded batch dataset consistently.

---

### Rank 5 · P4-ING-01 (🟡 Medium) — Missing `dispatch_log` / `cluster_results` Loader & Dispatch Fallback Defaults

* **Where:** [`src/ingest/upload_batches.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/ingest/upload_batches.py), [`backend/routers/dispatch.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/routers/dispatch.py#L266-L325)
* **Problem:**
  * `upload_batches.py` only uploads `batches` and `simulation_events`; `dispatch_log` and `cluster_results` have no bulk ingestion path.
  * `log_dispatch()` hardcodes `"store_id": "MY-KL-001"` and defaults omitted `"receiver_id"` to `"REC-01"`, while storing `"status": "dispatched"` (SQL schema comments document `'SCHEDULED' | 'IN_TRANSIT' | 'DELIVERED' | 'CANCELLED'`).
* **Fix:** Add optional `--dispatch-log` / `--clusters` ingestion support in `upload_batches.py`, validate/require `receiver_id` cleanly, and standardize `dispatch_log.status` enum comments across SQL and API handlers.

---

### Rank 6 · P4-RE-04 (🟡 Medium) — Missing DOSM PriceCatcher MYR Reference Lookup

* **Where:** [`src/ingest/upload_batches.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/ingest/upload_batches.py#L161), [`src/engine/rule_engine.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/engine/rule_engine.py#L93-L100)
* **Problem:** `upload_batches.py` sets `"market_price_myr": None`, and `assign_route()` does not yet accept or benchmark against DOSM PriceCatcher MYR commodity prices (`item.parquet` mapping is missing).
* **Fix:** Add DOSM item mapping + median MYR price lookup helper (with graceful fallback when absent) and populate `market_price_myr` in `upload_batches.py`.

---

### Rank 7 · P4-DB-05 (🟡 Medium) — `database/README.md` Documentation Drift

* **Where:** [`database/README.md`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/README.md#L11-L14), [`database/README.md`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/README.md#L163-L213)
* **Problem:**
  * References `sccsbjlmpxjligwckqpp.supabase.co` instead of `.env` configuration.
  * Lists inaccurate `receivers` column names (`latitude`, `longitude`, `daily_capacity_kg`, `contact_phone`) instead of `schema.sql`'s columns (`lat`, `lng`, `capacity`, `cold_storage`, `contact`, `accepted_categories`).
  * Omits `dispatch_log`, `cluster_results`, and the `Disposal` route, still mentions the 60+ batch JS seeder, and links to broken `file:///d:/hahaha/food-cleaning-ait201/...` paths.
* **Fix:** Rewrite Section 1, Section 4, and Section 6 of `database/README.md` to match `database/schema.sql`, `seed_receivers.sql`, and `upload_batches.py`.

---

### Rank 8 · P4-RE-05 (🔵 Phase 2) — ReFED 10-Destination Pathways

* **Where:** [`src/engine/rule_engine.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/engine/rule_engine.py), [`docs/PEMBAGIAN_TUGAS.md`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/docs/PEMBAGIAN_TUGAS.md)
* **Problem:** `rule_engine.py` implements the 4 Base routes (`Disposal`, `Normal Sale`, `Dynamic Markdown`, `Donation`). Phase 2 expansion to ReFED 10-destination surplus pathways (e.g., `Animal Feed`, `Composting`, `B2B Wholesale`, `Upcycling`) is not yet implemented.
* **Fix:** Add an optional Phase 2 mode/helper in `rule_engine.py` without breaking the existing 4-route tests.

---

## Baseline Already Fixed & Latest Verification Snapshot

* **Already resolved before `dc9409f`:**
  * `vite.config.js` `envDir: '..'` and `backend/config.py` `.env` loading.
  * `database/seed_receivers.sql` aligned to `REC-01`–`REC-20` with `cold_storage` and `contact`.
  * `backend/routers/recommend.py` includes `discount_fraction`, `markdown_preview`, and `total_surplus_volume = 0.0` default.
  * `upload_batches.py` merges `canonical_batch_table.csv` by key (`lot_id == batch_id`), and `rule_engine.py` handles `Disposal` (`dte < 0`), `Option B` ML early-warning overrides, and missing `store_id` guard.
  * `backend/routers/dispatch.py` & `transactions.py` supply `timestamp` for `simulation_events`, and `dispatch.py` / `dashboard_service.py` connect to Supabase.
* **Checks verified on 2026-12-19 (after Ranks 1–4):**
  * `pytest -q`: **61 passed** (`15.61s`)
  * `node --check frontend/vite.config.js` & `node --check scripts/seed_supabase_batches.js`: **exited 0**
  * `node scripts/seed_supabase_batches.js --dry-run`: **passed** (`59` batches, `prune=false`, `Discounts: [ 0, 15, 25, 100 ]`)
  * `python src/ingest/upload_batches.py --dry-run --refresh-dates`: **passed** (`990` batches with `expiry_date` shifted relative to `2026-12-19` — `Dynamic Markdown: 907`, `Donation: 83`, `discounts: [15.0, 25.0, 100.0]`; `2,644` `simulation_events`)
  * *Not verified in offline sandbox:* Live Supabase cloud data/schema state and Playwright E2E tests against live servers.

---

## Manual Steps Checklist (For You)

Run these outside the sandbox when ready to sync and verify live Supabase:

- [ ] **1. (Only if unsure / DB was reset) Verify `batches.discount_percent` is `NUMERIC(5, 2)` in Supabase SQL Editor:**
  ```sql
  SELECT data_type, numeric_precision, numeric_scale
  FROM information_schema.columns
  WHERE table_schema = 'public'
    AND table_name = 'batches'
    AND column_name = 'discount_percent';
  ```
  *Expected:* `numeric | 5 | 2`. *(If it shows `5 | 4`, run [`database/migrate_person4_critical.sql`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/migrate_person4_critical.sql) first.)*

- [ ] **2. Re-upload all 990 batches + fresh demo dates to Supabase:**
  ```powershell
  python src/ingest/upload_batches.py --refresh-dates
  ```
  *(Overwrites old `0.15` / `0.25` / `1.00` discounts with `15.0` / `25.0` / `100.0` and shifts `expiry_date` relative to today so dispatch isn't blocked by HTTP `409`.)*

- [ ] **3. Do NOT run `node scripts/seed_supabase_batches.js --prune`** unless you intentionally want to delete the 990-row dataset and keep only the 59-row `inventory_master.json` snapshot.

- [ ] **4. (Optional, for `market_price_myr` values) Ask Person 0 for `lookup_item.csv` / `item.parquet`:**
  * Place it in `data/raw/lookup_item.csv` or `data/processed/item.parquet` (or provide `data/processed/product_to_dosm_item.json`). [`src/engine/dosm_lookup.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/engine/dosm_lookup.py) will automatically populate `market_price_myr` on the next `upload_batches.py` run.

- [ ] **5. Quick live sanity check (optional):**
  * Start FastAPI (`uvicorn backend.main:app --reload`) and frontend (`npm run dev` inside `frontend/`).
  * Confirm `GET /api/batches` returns fresh DTE/expiry dates and `GET /api/dispatch-route/LOT-1000` succeeds without `409`.
