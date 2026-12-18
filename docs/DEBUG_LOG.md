# Debug Log — FreshGuard (`final-ait201`)

> Chronological troubleshooting record of root causes, database migrations, and cross-module fixes.

---

## 2026-11-17 — Spoilage Feature Schema & Vercel Proxy Fixes (`Ivannov-arch`)

### 0a. US `region` Features Causing Inference Mismatch in Malaysian Stores (`87bb99d`)
- **Symptom:** The Step 7 spoilage classifier trained on `7_perishable_goods_cleaned.csv` included US `region` one-hot columns unavailable in Malaysian retail inventory records (`lots_base.csv` / `inventory_master.csv`).
- **Root Cause:** Region columns were carried over from the US source dataset into the model feature schema, leaving region one-hots unset/mismatched during Malaysian store inference.
- **Fix:** Dropped US `region` columns and retrained the classifier strictly on 19 store-compatible, region-agnostic intake features (`src/ml/spoilage.py`, `models/spoilage_classifier.pkl`, `notebooks/step7_spoilage_classifier.ipynb`, `experiment.md`).

### 0b. Vercel `/api/*` Rewrite Pointing to Stale Backend URL (`3254dae`)
- **Symptom:** Deployed Vercel frontend `/api/*` proxy requests failed to reach the Render backend.
- **Root Cause:** `vercel.json` rewrite destination pointed to `https://freshguard-api.onrender.com/api/:path*` instead of the active service URL.
- **Fix:** Updated `vercel.json` rewrite destination to `https://final-ait201.onrender.com/api/:path*`.

---

## 2026-11-18 — Spoilage Class Imbalance Fix (`Ivannov-arch`)

### 0c. Minority `MODERATE` Recall Collapse (`4.38%`) in Unweighted XGBoost (`8686d95`)
- **Symptom:** Unweighted XGBoost achieved `67.33%` accuracy by favoring `LOW` and `HIGH` while missing almost all `MODERATE` boundary cases (`4.38%` recall).
- **Root Cause:** Empirical class imbalance (`MODERATE` = `16.37%` of 89,880 receipts) caused unweighted cross-entropy loss to neglect the minority `MODERATE` tier.
- **Fix:** Implemented Option 1 (hierarchical Tier-2 gate) and Option 2 (dual-weighted XGBoost in `src/ml/train_spoilage_dual_weighted.py`, `src/ml/spoilage.py`, `models/spoilage_classifier_dual_weighted.pkl`) to balance `MODERATE` and `HIGH` recall without SMOTE. *(Later finalized in `26d16aa` as Single-Tier Dual-Weighted `models/spoilage_classifier_final.pkl` with `apply_tier2=False`.)*

---

## 2026-12-04 — Person 4 Audit & Critical Tier Debugging

### 1. Silent Supabase Disconnection in Browser & Vite Middleware (`P4-API-01`)
- **Symptom:** Browser (`frontend/src/services/supabase.js`) skipped Supabase and fell back to local `/api/batches`; Vite middleware (`frontend/vite.config.js`) `syncToSupabase()` silently no-oped on batch/POS/dispatch mutations.
- **Root Cause:** Root `.env` only had `SUPABASE_URL` / `SUPABASE_ANON_KEY` / `NEXT_PUBLIC_SUPABASE_*` — no `VITE_SUPABASE_URL` or `VITE_SUPABASE_ANON_KEY`, no `frontend/.env`, and `vite.config.js` did not set `envDir: '..'`.
- **Fix:** Added `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` to `.env` and `.env.example`; set `envDir: '..'` and `SUPABASE_URL` / `SUPABASE_KEY` fallbacks in `frontend/vite.config.js`.
- **Verification:** `node --check frontend/vite.config.js` passed. *(Note: `npm --prefix frontend install` still required locally before running `vite dev`/`build`.)*

---

### 2. FastAPI Env Loading & `/api/recommend` Contract Drift (`P4-API-02`, `P4-RE-01`, `P4-DB-04`)
- **Symptom:**
  - `backend/` never called `load_dotenv()`, leaving `SUPABASE_URL` / `SUPABASE_KEY` empty when running Uvicorn locally.
  - `POST /api/recommend` in `backend/routers/recommend.py` omitted `discount_fraction`, causing `DashboardPage.jsx` (`ruleDecision?.discount_fraction ?? 0.30`) to fall back to `30%` on FastAPI, and defaulted `total_surplus_volume` to `100.0`.
  - `backend/routers/transactions.py` and `backend/routers/dispatch.py` omitted required `timestamp` (`TIMESTAMPTZ NOT NULL`) when writing to `simulation_events`.
- **Fix:** Created `backend/config.py` (`load_dotenv` + alias resolution), imported in `backend/main.py`, updated `recommend.py` (`discount_fraction` + `total_surplus_volume=0.0`), and wired `transactions.py` & `dispatch.py` to `backend/config.py` with UTC `timestamp`.
- **Verification:** Direct Python invocation confirmed `get_supabase_url()` / `get_supabase_key()` load from `.env` and `recommend_action()` returns `discount_percent: 25.0`, `discount_fraction: 0.25`. `python -m py_compile` passed on all edited Python modules.

---

### 3. `batches.discount_percent` Overflow & Stale CSV Values (`P4-DB-01`)
- **Symptom:** `database/schema.sql` defined `batches.discount_percent NUMERIC(5, 4)` (max `9.9999`), conflicting with `src/engine/rule_engine.py` (`0.0–100.0`). Live Supabase query `SELECT DISTINCT discount_percent FROM public.batches` showed `{0.00, 0.15, 0.25, 1.00}` from an older `lots_routed.csv` snapshot.
- **Root Cause:** `lots_routed.csv` had not been regenerated after `rule_engine.py` changed from fractions to `0–100`, and `frontend/vite.config.js` (`rowToSupabase`) also wrote fractions (`0.20`, `0.35`).
- **Fix:**
  - Widened `batches.discount_percent` to `NUMERIC(5, 2)` in `database/schema.sql` and `database/migrate_person4_critical.sql` (executed in Supabase SQL Editor).
  - Updated `rowToSupabase()` in `frontend/vite.config.js` to store `0–100` tiers (`15`, `25`, `40`, `100`).
  - Regenerated `data/processed/lots_routed.csv` and `output/lots_routed.csv` via `python src/engine/evaluate_inventory.py --input data/processed/lots_base.csv --output data/processed/lots_routed.csv` (990 rows, `discount_percent` in `[15.0, 25.0, 100.0]`; Option B `is_surplus` logic retained per owner decision: 907 Dynamic Markdown, 83 Donation).
- **Pending Live Step:** Re-run `python src/ingest/upload_batches.py` to upsert the refreshed `discount_percent` values into Supabase `batches`.

---

### 4. Duplicate `CAN-*` Batches in Supabase (`1,980` → `990`)
- **Symptom:** `SELECT * FROM public.v_dashboard_summary;` returned **1,980** `total_batches` (`1,482` Normal Sale, `332` Markdown, `166` Donation) — exact 2× of the 990-row dataset.
- **Root Cause:** Legacy rows using `CAN-*` `batch_id`s (990 rows) coexisted alongside current `LOT-*` rows (990 rows).
- **Investigation:** Verified `dispatch_log` and `simulation_events` both had **0** rows referencing `CAN-%`, and `data/processed/simulation_events.csv` uses `LOT-*` for all 2,644 events.
- **Fix:** Executed `DELETE FROM public.batches WHERE batch_id LIKE 'CAN-%';` in Supabase SQL Editor; `v_dashboard_summary` confirmed restored to **990** batches.

---

### 5. `receivers` ID & Column Mismatch (`P4-DB-02`)
- **Symptom:** `database/seed_receivers.sql` seeded 15 `RCV-001`–`RCV-015` rows without `cold_storage`, whereas `backend/routers/dispatch.py`, `frontend/vite.config.js`, `DispatchPage.jsx`, `DispatchRouteMap.jsx`, and `data/processed/receivers_list.csv` all use `REC-01`–`REC-20`, causing `dispatch_log.receiver_id` FK errors.
- **Fix:** Added `cold_storage` and `contact` columns to `public.receivers` (`schema.sql` & `migrate_person4_critical.sql`), deleted unreferenced `RCV-%` rows, and updated `database/seed_receivers.sql` to upsert `REC-01`–`REC-20` (executed in Supabase SQL Editor).

---

### 6. FastAPI Services & Receivers Disconnected from Supabase (`P4-API-03`)
- **Symptom:**
  - `backend/services/batch_service.py` and `backend/services/dashboard_service.py` read/wrote only local `inventory_master.json`/`.csv` and never queried `v_dashboard_summary`.
  - `frontend/src/components/dashboard/DispatchPage.jsx` used a hardcoded 4-receiver array (`DEFAULT_RECEIVERS`).
  - During live `uvicorn` testing of `GET /api/batches`, 200 Supabase rows were returned (`total_batches: 200`), but `"source": "supabase_cloud"` was stripped from the JSON response.
- **Root Cause:** `BatchResponse` in `backend/schemas/batch.py` lacked a `source` field (`Optional[str] = None`), causing Pydantic response serialization to drop it.
- **Fix:**
  - Wired `dashboard_service.py` to query `v_dashboard_summary` (and `DashboardSummary` schema updated with optional KPI fields).
  - Wired `batch_service.py` CRUD operations to Supabase `batches` (with local fallback) and added `source: Optional[str] = None` to `BatchResponse` (`backend/schemas/batch.py`).
  - Added `GET /api/receivers` in `backend/routers/dispatch.py` and `frontend/vite.config.js`, and wired `DispatchPage.jsx` + OSRM receiver matching to live Supabase `receivers`.

---

### 7. Rule Engine Python vs JS Parity & `markdown_preview` (`P4-RE-02`)
- **Symptom:** `frontend/vite.config.js` (`/api/recommend`) overwrote `discount_percent` / `expected_value_myr` with a 40% markdown preview even when `recommended_route === 'Donation'`, while `rule_engine.py` returned `0.0` expected value for `Donation` and non-zero `discounted_price_myr` for `Disposal`.
- **Fix:**
  - Updated `_make_result()` in `src/engine/rule_engine.py` so `discounted_price_myr = 0.0` for both `Donation` and `Disposal`.
  - Aligned `backend/routers/recommend.py` and `frontend/vite.config.js` to return truthful top-level `discount_percent` / `expected_value_myr` plus a `markdown_preview` object for the UI.
  - Updated `DashboardPage.jsx` and `InventoryFefoRiskPage.jsx` to consume `markdown_preview` with fallback.

---

### 8. Positional CSV Merge & Missing `store_id` Guard (`P4-RE-03`)
- **Symptom:** `src/ingest/upload_batches.py` (`transform_batches`) merged `canonical_batch_table.csv` (990 rows) onto `lots_routed.csv` by positional index (`reset_index(drop=True)`), risking silent data corruption if `lots_routed.csv` had a subset of rows (e.g., 59 rows from `inventory_master.csv`). `evaluate_lot_dataframe()` also failed if `store_id` column was omitted.
- **Fix:** Replaced positional assignment in `upload_batches.py` with `lots.merge(can, left_on="lot_id", right_on="batch_id", how="left")`, added `"Disposal"` to `validate_batches()` and `evaluate_inventory.py` `_print_report()`, added `store_id` default guard in `rule_engine.py`, and added 3 regression tests (`TestHighPriorityRegressions` in `tests/test_rule_engine.py`).
- **Verification:** `pytest tests/test_rule_engine.py -v` (**52/52 passed in 0.97s**); `python src/ingest/upload_batches.py --dry-run` (**990 canonical matches**, 2,644 events validated).

---

### 9. Remaining Open Items (Tracked in `docs/PERSON_4_FIXING.md`)
- **Manual/Outside:** Run `python src/ingest/upload_batches.py` live to refresh `discount_percent` (`15.00 / 25.00 / 100.00`) in Supabase `batches`; run `npm --prefix frontend install` before `npm --prefix frontend run dev`.
- **Medium / Phase 2:** `P4-DB-03` (enum/status vocabulary alignment), `P4-DB-05` (`database/README.md` & doc project ref sync), `P4-RE-04` (DOSM `item.parquet` market price lookup), `P4-ING-01` (`dispatch_log`/`cluster_results` ingestion & `seed_supabase_batches.js`), `P4-RE-05` (ReFED 10-destination upgrade).
### 6. Remaining Open Items (Tracked in `docs/PERSON_4_FIXING.md`)
- **High:** `P4-API-03` (wire FastAPI `batch_service.py` & `dashboard_service.py` + `receivers` to Supabase), `P4-RE-03` (`upload_batches.py` join on `lot_id == batch_id` instead of positional index). *(Note: `P4-RE-02` `dte < 0` Python/JS parity resolved in Section 7 below.)*
- **Medium / Phase 2:** `P4-DB-03`, `P4-DB-05`, `P4-RE-04` (DOSM `item.parquet` market price lookup), `P4-ING-01`, `P4-RE-05` (ReFED 10-destination upgrade).

---

## 2026-12-04 — Decision Making & Report Consistency Debugging (`Ivannov-arch`)

### 7. Python/JS `DTE < 0` Bio-Waste Parity & Surplus Quota Leakage (`P4-RE-02`)
- **Symptom:** `frontend/vite.config.js` (`/api/recommend`) and `DispatchPage.jsx` routed expired lots (`DTE < 0`) to `Disposal` (`waste_compost`), whereas `src/engine/rule_engine.py` (`assign_route()`) clamped `days_to_expiry` with `max(int(days_to_expiry), 0)` and still routed expired stock to `Donation` (`closed_ngo`) or `50%` markdown, while `evaluate_lot_dataframe()` included `DTE < 0` lots in `total_surplus_volume`.
- **Root Cause:** `P4-RE-02` parity gap between frontend Food Act 1983 compliance gate and Python `rule_engine.py`.
- **Fix:** Added `DISPOSAL_CHANNEL = "waste_compost"` and Tier 0 check (`raw_dte < 0`) in `src/engine/rule_engine.py` returning `recommended_route="Disposal"`, `discount=0.0`, `expected_value_myr=0.0`, `moral_hazard_flag=False`; excluded `days_to_expiry < 0` rows from `store_surplus_volume` in `evaluate_lot_dataframe()`. Updated `tests/test_rule_engine.py` to test `DTE = 0` (`Donation`) vs `DTE < 0` (`Disposal`).
- **Verification:** `evaluate_lot_dataframe()` on `lots_base.csv` returned `{'Dynamic Markdown': 907, 'Donation': 83}`; `assign_route(days_to_expiry=-2, ...)` returned `'Disposal'`; `recommend_action({'days_to_expiry': -1, ...})` returned `Disposal / waste_compost`.

---

### 8. Tier 3 ML Early-Warning Override Disconnected from `/api/recommend`
- **Symptom:** When `DTE > 3` and `quantity <= demand_forecast_3d`, `/api/recommend` always returned `Normal Sale (0%)` even if the Dual-Weighted XGBoost classifier flagged the batch as `HIGH` or `MODERATE` spoilage risk.
- **Root Cause:** `InventoryFefoRiskPage.jsx` did not forward `risk_label` to `/api/recommend`, neither `assign_route()` (`src/engine/rule_engine.py`), `backend/routers/recommend.py`, nor `frontend/vite.config.js` accepted `risk_label`, and `vite.config.js` `markdownTierFraction` (`MARKDOWN_TIERS[dte] || 0.15`) would have overwritten a `25%` `HIGH` override back to `15%`.
- **Fix:**
  - Added `ML_OVERRIDE_DISCOUNTS = {"HIGH": 0.25, "MODERATE": 0.15}`, `_normalize_risk_label()`, and optional `risk_label` parameter to `assign_route()` and `evaluate_lot_dataframe()` (`src/engine/rule_engine.py`).
  - Forwarded `risk_label` in `backend/routers/recommend.py`, `frontend/vite.config.js` (also fixing `markdownTierFraction` to honor `discount > 0`), and `InventoryFefoRiskPage.jsx`.
  - Added `TestMlEarlyWarningOverride` (3 tests) to `tests/test_rule_engine.py`.
- **Verification:** All **39 test methods (49 parametrized test cases)** in `tests/test_rule_engine.py` passed via Python test runner (`0 failures`); `recommend_action({'days_to_expiry': 7, ..., 'risk_label': 'high'})` returned `Dynamic Markdown (25.0%)`. *(Note: `node`/`npm run build` blocked by sandbox `Access is denied`; JS edits verified by inspection.)*

---

### 9. Legacy EDA Figures & Technical Report Drift (`New_final_report.tex` & `main.md`)
- **Symptom:** Sections 2.4, 3.3, 4.1–4.2, and 5.1.2 in `report/New_final_report.tex` and `main.md` contained contradictions with the live codebase and cleaned datasets:
  - `eda_fig1` plotted old `65.9% / 20.0% / 14.1%` counts + SMOTE note (contradicting Table 2's `42.42% / 16.37% / 41.21%` and SMOTE-discarded text).
  - `eda_fig2` (`6d/5d/3d`) and `eda_fig3` (`Ready_to_Eat` highest HIGH `27.3%`, `Frozen_Meals` `3.8%`) used legacy `spoilage_risk` instead of `waste_pct` (`Frozen_Meals HIGH 63.2%`, `Beverages 42.0%`, `Meat 40.9%`, `Seafood 40.3%`).
  - `eda_fig7_correlation_heatmap.png` was missing from `report/figures/` and cited `spoilage_risk` correlations (`Temp Deviation +0.32`, `Handling Score -0.39`) instead of `waste_pct` (`stock_pressure +0.52`, `days_until_expiry +0.38`, `storage_temp -0.33`).
  - `eda_fig5` reported `63.0% / 29.0% / 8.0%` vehicle tiers instead of `11_food_waste_archive_cleaned.csv` actuals (`96.8% / 3.1% / 0.2%`).
  - Report listed outdated Supabase table names (`inventory_master`, `food_banks`, `ml_evaluation_metrics`), stale receiver list (`Pit Stop Community Cafe`, `2,500 kg`), `channel='closedngo'` OCR typo, `45` test count, and `1,966`/`1,510` confusion matrix text instead of `1,969`/`1,507`.
- **Fix:** Regenerated all 5 EDA figures from cleaned CSVs into `docs/figures/` and `report/figures/`, and updated `report/New_final_report.tex` and `main.md` to match the live schema, active 4 receivers (`1,670 kg`), `39/49` tests, and `waste_pct` EDA statistics. *(Pending: recompile `report/New_final_report.tex` to `main.pdf` via Overleaf/MiKTeX.)*

---

## 2026-12-19 — Person 4 Post-`dc9409f` Regression & Sync Fixes

### 10. `discount_percent` Scale Split (`0–1` vs `0–100`) & JS Seeder Wipe Risk (`P4-REG-01`, `P4-REG-02`)
- **Symptom:** Commit `dc9409f` reverted `_row_to_supabase` (`backend/services/batch_service.py`), `rowToSupabase` (`frontend/vite.config.js`), and `scripts/seed_supabase_batches.js` to write `0.0–1.0` fractions assuming `NUMERIC(5, 4)`, while `rule_engine.py`, `lots_routed.csv`, `upload_batches.py`, and `schema.sql` (`NUMERIC(5, 2)`) use `0–100`. Additionally, `seed_supabase_batches.js` deleted every Supabase `batches` row not in 59-row `inventory_master.json`.
- **Fix:** Restored `0.00–100.00` scaling across all three writers, gated `seed_supabase_batches.js` stale deletion behind `--prune`, added `--dry-run`, and aligned its routing with `rule_engine.py` (FEFO, ML risk overrides, 30% donation quota cap).

### 11. 59-Row Local vs 990-Row Cloud CRUD & Stale Demo Dates (`P4-SYNC-01`, `P4-SYNC-02`, `P4-ING-01`, `P4-RE-04`, `P4-DB-05`)
- **Symptom:** `update_batch`/`delete_batch` returned `None` for `LOT-*` batches outside 59-row `inventory_master.json`; `lots_routed.csv` still had `2026-10-31` dates (causing HTTP `409` on dispatch); `upload_batches.py` lacked `dispatch_log`/`cluster_results` loaders and DOSM `market_price_myr` wiring; `database/README.md` was stale.
- **Fix:** Added Supabase fallback + guarded CSV sync (`_sync_csv_mutation`) in `batch_service.py`; added `--refresh-dates`, `dispatch_log`, and `--clusters` loaders to `upload_batches.py`; required `batch_id`/`receiver_id` in `POST /api/dispatch`; added `src/engine/dosm_lookup.py` (`339` `item_code` medians, returning `None` until Person 0 supplies `lookup_item.csv`/`item.parquet`); updated `database/README.md`.
- **Verification:** `pytest -q` (**61 passed in 12.02s**), `node --check` passed, and live `python src/ingest/upload_batches.py --refresh-dates` upserted **990** `batches`, **2,644** `simulation_events`, and **1** `dispatch_log` row with zero errors.
