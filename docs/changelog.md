# Project Changelog — AIT201 Data Pipeline
**Scope:** All dataset work done on the data/preprocessing side  
**Author:** Jeffrey Khang (Data Person) & Team  
**Last Updated:** 2026-12-19

---

## How to Read This Log
- Each entry is dated and tagged with a **type**: `AUDIT`, `CLEAN`, `FIX`, `FEAT`, `BOOTSTRAP`, `GIT`, `BUG`
- Entries marked 🔴 introduced a known problem that was later corrected
- Entries marked ✅ are confirmed correct and stable
- Entries marked 🔧 are corrections to earlier mistakes

---

## 2026-10-31

### [AUDIT] Initial Dataset Audit Against AI Instruction Specifications ✅
**Files checked:**
- `7. Grocery_Inventory new v1.csv`
- `7. perishable_goods_management.csv`
- `8. data_dictionary.csv` *(later found to be schema doc only — data file missing)*
- `8. holidays_events.csv`
- `11. food_waste_ml_1000.csv`
- `11. pricecatcher_2026-10.csv`
- `11. archive/food_waste_dataset.csv`
- `11. archive/data_dictionary.csv`

**Problems documented:**
| Dataset | Problem |
|---|---|
| Grocery Inventory | Column misspelled as `Catagory` |
| Grocery Inventory | 1 null in `Catagory` — Row 574, Cabbage |
| Step 8 | Main data CSV was missing — only data dictionary present |
| Food Waste ML | `product_encoded` has no category name mapping |
| Food Waste ML | All numeric features min-max scaled [0,1] — real values lost |
| Food Waste Archive | 5 columns with ~2–3% null values |
| PriceCatcher | `premise_code` and `item_code` are numeric codes — no lookup table |

**Output:** `docs/dataset_audit.md` created (later updated twice on same day)

---

### [AUDIT] Dataset Audit Updated — Step 8 Files Added ✅
After re-upload of Step 8 folder:
- Confirmed `train.csv` (3M rows, Favorita/Ecuador), `stores.csv`, `oil.csv`, `holidays_events.csv`, `transactions.csv` all present
- Found `oil.csv` → `dcoilwtico` has 43 null values on public holidays (expected behaviour, not an error)
- Found `sell_price` is completely absent from all Step 8 files
- Found `onpromotion` in `test.csv` ranges 0–646 (not binary as expected)
- Updated `docs/dataset_audit.md`

---

## 2026-11-03

### [CLEAN] First Cleaning Attempt — Grocery Inventory ✅
**Script:** Manual (later replaced by `clean_datasets.py`)  
**Input:** `data/raw/7. Grocery_Inventory new v1.csv`  
**Output:** `food_cleaning_ait201/processed data set/7. Grocery_Inventory_cleaned.csv` *(old path, later moved)*

**Changes made:**
- Renamed `Catagory` → `Category`
- Filled Row 574 (Cabbage) → `Fruits & Vegetables`

---

### [GIT] Git LFS Setup ✅
**Reason:** 3 files too large for standard git commit (would exceed GitHub 100MB limit)

**Files tracked via Git LFS:**
| File | Size |
|---|---|
| `data/raw/8. .../train.csv` | 116.2 MB |
| `data/raw/11. pricecatcher_2026-10.csv` | 31.6 MB |
| `data/raw/7. perishable_goods_management.csv` | 20.1 MB |

**Commands run:**
```bash
git lfs install
git lfs track "data/raw/8. store-sales-time-series-forecasting/train.csv"
git lfs track "data/raw/11. pricecatcher_2026-10.csv"
git lfs track "data/raw/7. perishable_goods_management.csv"
```
**`.gitattributes` created** with LFS rules for the 3 files above.

---

### [GIT] All Raw Datasets Committed ✅
- Deleted `.gitignore` restriction on `data/` folder
- Force-added all remaining raw files
- Commit: `feat: add all remaining raw datasets`

---

## 2026-11-09

### [CLEAN] Full Professional Preprocessing Pipeline — All Datasets ✅
**Script:** `clean_datasets.py`  
**Output folder:** `data/processed/`

**10 steps applied to every dataset:**
1. Schema enforcement (correct dtypes, rename typos, strip `$`/`%`)
2. Food-only filter (remove non-food rows)
3. Null imputation (category-level median/mode)
4. Duplicate removal
5. Domain validation (clip negative quantities, Waste ≤ Purchase)
6. Outlier capping — Winsorisation at 1st–99th percentile
7. Datetime features (`year`, `month`, `day`, `day_of_week`, `week`, `quarter`, `is_weekend`)
8. Domain features (`days_until_expiry` for FEFO, binary `onpromotion` for M5)
9. String cleanup (strip whitespace, consistent casing)
10. Sort (chronological + logical key order)

**Per-dataset changes:**

| Dataset | Rows Before | Rows After | Key Actions |
|---|---|---|---|
| Grocery Inventory | 990 | 990 | Renamed col, filled null, stripped `$`/`%`, parsed dates, added `days_until_expiry` |
| Perishable Goods | 100,000 | 89,880 | Removed Pharmaceuticals (10,120 rows) |
| M5 Train | 3,000,888 | 1,273,104 | Removed 19 non-food families |
| M5 Test *(new)* | 28,512 | 12,096 | Same food filter + fixed `onpromotion` 0–646 → binary 0/1 |
| Oil | 1,218 | 1,218 | Forward-filled + back-filled 43 holiday nulls |
| Retail Sales | 25,000 | 6,844 | Kept Groceries only |
| Food Waste Archive | 8,000 | 8,000 | Imputed 1,067 nulls across 5 columns |
| PriceCatcher | 1,279,987 | 1,279,987 | Capped 2,389 extreme prices |

**Winsorisation summary (values capped):**
- Grocery: 45 values across 5 columns
- Perishable: ~8,607 values across 7 columns
- M5 Train: 6,366 sales values
- Oil: 13 price values
- Transactions: 1,654 values
- Retail: ~739 values across 6 columns
- Food Waste Archive: ~588 values across 5 columns
- PriceCatcher: 2,389 price values

> 🔴 **Known issue flagged but not fixed at this stage:** 496 rows in Grocery Inventory where `Expiration_Date < Date_Received` (days_until_expiry < 0). These were kept with a warning. This later caused the ML class imbalance problem — see 2026-11-13 entry.

---

### [BOOTSTRAP] Initial Bootstrapping — Jitter Method 🔴
**Script:** `bootstrap_datasets.py`  
**Output folder:** `data/processed/bootstrapped/`  
**Method:** Stratified resampling with replacement + Gaussian noise (σ = 1% of column std)

| Dataset | Before | After | Stratified by |
|---|---|---|---|
| Food Waste ML | 1,000 | 5,000 | `risk_level` |
| Grocery Inventory | 990 | 5,000 | `Category` + `Status` |
| Food Waste Archive | 8,000 | 25,000 | `Food_Category` + `Waste_Level` |

> 🔴 **Problem introduced:** Jitter/noise augmentation adds noise to each column independently, breaking the natural correlations between columns. For example, a HIGH RISK product should simultaneously have short shelf life AND high waste AND high spoilage sensitivity — but adding noise column-by-column does not guarantee this. This was flagged by the ML engineer as a cause of model confusion. Fixed on 2026-11-13.

---

### [GIT] Commits and Push ✅
- Pulled from remote with `git pull --rebase origin main`
- Squashed all data commits into one: `"bootstrapping and data processed"`
- Force pushed to `origin/main`
- Updated remote URL: `food-cleaning-ait201` → `final-ait201` (repo renamed on GitHub)
- Added `README.md` with notice for teammates to run `git pull --rebase origin main`

> ⚠️ Force push was required because history was rewritten. No teammate work was deleted — all their commits below `a335169` are intact.

---

### [GIT] Preprocessing Report Added ✅
**File:** `docs/preprocessing_report.md`  
Full documentation of all 12 datasets — problems found, actions taken, bootstrapping methodology, and final file inventory.

---

## 2026-11-13

### [AUDIT] ML Engineer Report Received — Class Imbalance Identified 🔴
**From:** Person 1 (ML Engineer)  
**Problem:** Severe class imbalance in `spoilage_risk` after ML pipeline:
- LOW: 920 samples (93%)
- MODERATE: 53 samples (5.3%)
- HIGH: 17 samples (1.7%)

**Root causes traced back to data side:**
1. **496 broken expiry rows** (flagged 2026-11-09 but not fixed) — when ML engineer dropped rows with `shelf_life_days <= 0`, these were removed, disproportionately gutting HIGH RISK (short shelf-life) samples
2. **Jitter bootstrapping** broke inter-column correlations — synthetic HIGH RISK rows were statistically inconsistent

**ML engineer tested 6 algorithmic fixes — all failed:**
| Method | Recall on HIGH | Global Accuracy |
|---|---|---|
| Class weights (40× penalty) | 0% | — |
| SMOTE | 0% | Overfitting |
| SMOTEENN | 27% | 38% (collapsed) |
| Gaussian generative model | 18% | 73% |
| Threshold tuning | 18% | 54% |
| Median imputation reconstruction | 0% | 93% |

**Conclusion:** ML-side solutions maxed out. Fix must come from data side.

---

### [FIX] Fix 1 — Repair 496 Broken Expiry Date Rows 🔧
**Script:** `clean_datasets.py` (updated)  
**File affected:** `data/processed/7_grocery_inventory_cleaned.csv`

**What was wrong:** 496 rows had `Expiration_Date < Date_Received`, making `days_until_expiry` negative. These were left in the dataset as flagged but broken data. The ML engineer had to drop them, losing most HIGH RISK (short shelf-life) product examples.

**Fix applied:** Instead of dropping or leaving broken, impute `Expiration_Date` using the **category-level median shelf life** calculated from valid rows in the same `Category`.

```
For each broken row:
  median_shelf_life = median(days_until_expiry) of valid rows in same Category
  Expiration_Date   = Date_Received + median_shelf_life (days)
  days_until_expiry = median_shelf_life
```

**Result:** 496 rows repaired, 0 rows lost. HIGH RISK samples restored.

---

### [FIX] Fix 2 — Replace Jitter Bootstrap with SMOTE 🔧
**Script:** `bootstrap_datasets.py` (updated)  
**Files affected:** All 3 bootstrapped datasets

**What was wrong:** Jitter bootstrap added Gaussian noise to each column independently. This ignored correlations between columns — a synthetic HIGH RISK row could have short shelf life but zero waste, which is physically incoherent. The ML engineer confirmed this confused the model.

**Fix applied:** Replaced with **SMOTE** (Synthetic Minority Oversampling Technique):
- SMOTE synthesises new rows by interpolating *between real nearest-neighbour rows*
- Inter-column relationships are preserved because the new row is a blend of real examples
- For datasets with categorical columns: **SMOTE-NC** (Nominal & Continuous) used instead

**Per-dataset SMOTE strategy:**

| Dataset | Method | Stratify by | Before | After |
|---|---|---|---|---|
| Food Waste ML | SMOTE | `risk_level` | 1,000 | 5,000 |
| Grocery Inventory | SMOTE-NC | `Category` + `Status` | 990 | 5,000 |
| Food Waste Archive | SMOTE-NC | `Food_Category` + `Waste_Level` | 8,000 | 25,000 |

---

### [GIT] Fixes Committed and Pushed ✅
- Updated `clean_datasets.py` with Fix 1
- Updated `bootstrap_datasets.py` with Fix 2 (SMOTE)
- Regenerated all processed and bootstrapped files
- Updated this changelog
- Commit: `fix: repair 496 broken expiry rows + replace jitter bootstrap with SMOTE`
- Normal push (no force push)

---

## File Inventory (Current State)

### `data/processed/`
| File | Rows | Notes |
|---|---|---|
| `7_grocery_inventory_cleaned.csv` | 990 | Fixed — 496 expiry rows repaired |
| `7_perishable_goods_cleaned.csv` | 89,880 | Pharmaceuticals removed |
| `8_m5_train_food_cleaned.csv` | 1,273,104 | 14 food families only |
| `8_m5_test_food_cleaned.csv` | 12,096 | Food filter + binary onpromotion |
| `8_stores_cleaned.csv` | 54 | String cleanup only |
| `8_oil_cleaned.csv` | 1,218 | 43 holiday nulls filled |
| `8_holidays_events_cleaned.csv` | 350 | Date parsed |
| `8_transactions_cleaned.csv` | 83,488 | Outliers capped |
| `8_retail_sales_food_cleaned.csv` | 6,844 | Groceries only |
| `11_food_waste_ml_cleaned.csv` | 1,000 | Already clean |
| `11_food_waste_archive_cleaned.csv` | 8,000 | 1,067 nulls imputed |
| `11_pricecatcher_cleaned.csv` | 1,279,987 | 2,389 price outliers capped |

### `data/processed/bootstrapped/`
| File | Original | Bootstrapped | Method |
|---|---|---|---|
| `7_grocery_inventory_bootstrapped.csv` | 990 | 5,000 | SMOTE-NC |
| `11_food_waste_ml_bootstrapped.csv` | 1,000 | 5,000 | SMOTE |
| `11_food_waste_archive_bootstrapped.csv` | 8,000 | 25,000 | SMOTE-NC |

### Scripts
| File | Purpose |
|---|---|
| `clean_datasets.py` | Full preprocessing pipeline — run this to regenerate `data/processed/` |
| `bootstrap_datasets.py` | SMOTE bootstrapping — run this after clean_datasets.py |

---

## Quick Reference — All Issues & Resolutions

| Date | Issue | Status |
|---|---|---|
| 2026-10-31 | Step 8 main data CSV missing | ✅ Resolved — uploaded 2026-11-03 |
| 2026-10-31 | `Catagory` column typo | ✅ Fixed in clean_datasets.py |
| 2026-10-31 | 1 null in Grocery (Cabbage) | ✅ Fixed — `Fruits & Vegetables` |
| 2026-10-31 | Oil.csv 43 holiday nulls | ✅ Fixed — forward/back fill |
| 2026-10-31 | Food Waste Archive 1,067 nulls | ✅ Fixed — category-level imputation |
| 2026-10-31 | PriceCatcher codes have no lookup | ⚠️ Open — DOSM lookup table not in repo |
| 2026-10-31 | Food Waste ML product_encoded has no label mapping | ⚠️ Open — original mapping unknown |
| 2026-11-09 | 496 broken expiry rows in Grocery | ✅ Fixed 2026-11-13 — median imputation |
| 2026-11-09 | Jitter bootstrap breaks column correlations | ✅ Fixed 2026-11-13 — replaced with SMOTE |
| 2026-11-13 | ML class imbalance (HIGH 1.7%) | ✅ Root cause fixed via Fix 1 + Fix 2 |
| 2026-11-16 | Step 7 Spoilage Classifier ML & Git LFS | ✅ Completed — XGBoost Champion + Continuous Tier 2 |
| 2026-11-16 | Step 11 Smart Dispatch Cargo Estimator | ✅ Completed — XGBoost Regressor (R² = 95.5%, MAE = 1.37 kg) |
| 2026-11-16 | Person 2 FastAPI integration (ML spoilage, OSRM dispatch, dashboard) | ✅ Completed (`f289d10`) |
| 2026-11-17 | Spoilage 19-feature store-compatible refactor & deployment preps | ✅ Completed (`87bb99d`, `9d447f3`, `3254dae`) |
| 2026-11-18 | UI/UX polish & Dual-Weighted Spoilage Classifier (Option 1 + Option 2) | ✅ Completed (`3c71fd7`, `8686d95`) |
| 2026-12-04 | Rule Engine Tier 0 (`DTE < 0` Disposal) & Tier 3 ML Override + 39/49 tests | ✅ Completed (`92a1b09`) |
| 2026-12-04 | EDA figures regenerated from cleaned datasets & LaTeX/`main.md` synced | ✅ Completed (`92a1b09`, `decd599`) |
| 2026-12-04 | Person 4 Critical fixes (env, schema, receivers, `/api/recommend`, dedup) | ✅ Code & SQL migration done; re-run `upload_batches.py` live to refresh `discount_percent` |
| 2026-12-04 | Person 4 High fixes (`P4-API-03`, `P4-RE-02`, `P4-RE-03`, `BatchResponse.source`) | ✅ Implemented & verified (52/52 tests passed; live `/api/batches` returned 200 Supabase rows) |
| 2026-12-04 | Person 4 Medium/Phase 2 items (`P4-DB-03`, `P4-DB-05`, `P4-RE-04`, `P4-ING-01`, `P4-RE-05`) | ⚠️ Documented in `docs/PERSON_4_FIXING.md` — pending implementation |

---

## 2026-11-16

### [FEAT] Step 7 Spoilage Classifier & Two-Tier Policy Architecture ✅
**Author:** Person 1 (Tech Lead & ML Tabular)  
**Deliverables:**
- Notebook: `notebooks/step7_spoilage_classifier.ipynb` (33 cells, 100% English, fully verified syntax)
- Inference Module: `src/ml/spoilage.py` (`predict_spoilage_risk()`, `sort_by_fefo()`, `apply_continuous_tier2()`)
- Serialized Model: `models/spoilage_classifier.pkl` (1.55 MB, Git LFS tracked)
- Technical Report: `experiment.md`

**Key Technical Details:**
- **Zero-Leakage Guarantee:** Dropped all 8 post-sale outcome columns (`units_sold`, `units_wasted`, `revenue`, `profit`, `waste_cost`, `discount_pct`, `markdown_applied`, `was_spoiled`). Only 24 operational pre-sale features used.
- **Algorithm Benchmark:** Evaluated Random Forest (63.9%), Gradient Boosting (66.8%), AdaBoost (59.1%), LightGBM, and XGBoost. Champion selected: **XGBoost** (**67.41% Accuracy**, **69.1% Recall on HIGH**, **90.3% Recall on LOW**, 1.88s training).
- **Two-Tier Architecture:** Integrated Continuous Bayesian Time-Decay Escalation Tier 2 with domain half-life values (`CATEGORY_TAU_DAYS`).
- **External Validation:** Tested against unlabelled `data/processed/7_grocery_inventory_cleaned.csv` achieving **92.5% alignment** and **100% precision on HIGH**.

---

### [FEAT] Step 11 Smart Dispatch Cargo & Logistics Estimator ✅
**Author:** Person 1 (in collaboration with Person 5: Logistics & Routing)  
**Deliverables:**
- Serialized Model: `models/dispatch_cargo_estimator.pkl` (0.35 MB)
- Inference Module: `src/ml/dispatch_estimator.py` (`estimate_dispatch_cargo()`)

**Key Technical Details:**
- **Zero Target Leakage:** Trained purely on operational dispatch variables (`Purchase_Quantity`, `Daily_Demand`, `Shelf_Life_Days`, `Storage_Temperature`, `Business_Type`, `Food_Category`, `Weather`, `Promotion`). No post-hoc outcome variables leaked.
- **Model Performance:** **$R^2 = 95.45\%$**, **$\text{MAE} = 1.37\text{ kg}$**, **$\text{RMSE} = 1.94\text{ kg}$**.
- **Logistics Integration:** Automatically outputs cargo weight (kg), vehicle category (Motorcycle Courier $\le 25\text{ kg}$, Cargo Van $25\text{--}150\text{ kg}$, Heavy Truck $>150\text{ kg}$), cold-chain refrigeration requirement, temperature specs, and target facility type (Cold-Storage Food Bank vs Standard Pantry).
- **Chained Integration:** Plugs directly into `predict_spoilage_risk()` output to feed Person 5's OSRM routing engine.

---

### [FEAT] Person 2 FastAPI Integration — ML Spoilage, OSRM Dispatch & Dashboard ✅
**Commit:** `f289d10` (`Ivannov-arch`)  
**Files updated:** `backend/main.py`, `backend/routers/batches.py`, `backend/routers/dispatch.py`, `backend/routers/recommend.py`, `backend/schemas/batch.py`, `backend/services/batch_service.py`, `backend/services/dashboard_service.py`, `docs/INDEPENDENT_TASKS.md`, `docs/PEMBAGIAN_TUGAS.md`, `docs/WORKSTEPS.md`
- Integrated ML spoilage inference, OSRM routing (`/api/dispatch-route/{batch_id}`), clearance recommendation (`/api/recommend`), and live dashboard summary metrics into FastAPI.

---

## 2026-11-17

### [REFACTOR] Drop US Region Features from Spoilage Classifier (19 Features) ✅
**Commit:** `87bb99d` (`Ivannov-arch`)  
**Files updated:** `src/ml/spoilage.py`, `models/spoilage_classifier.pkl`, `notebooks/step7_spoilage_classifier.ipynb`, `experiment.md`
- Removed US-specific `region` one-hot columns so the classifier relies strictly on 19 store-compatible intake features.

### [DOCS] Presentation References & Scratch Utilities ✅
**Commit:** `221465a` (`Ivannov-arch`)  
**Files added:** `docs/PPT_REFERENCES/*`, `scratch/check_deliverables.py`, `scratch/patch_notebook.py`, `scratch/retrain_no_region.py`
- Added slide/presentation reference notes and helper scripts for retraining without region features and checking deliverables.

### [FEAT] Deployment Preparation & Vercel API Rewrite Fix ✅
**Commits:** `9d447f3`, `3254dae` (`Ivannov-arch`)  
**Files added/updated:** `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `render.yaml`, `vercel.json`, `frontend/vercel.json`, `backend/main.py`, `backend/routers/{batches,dispatch,transactions}.py`, `backend/schemas/batch.py`, `backend/services/batch_service.py`, `frontend/src/components/dashboard/DashboardPage.jsx`
- Added containerization (`Dockerfile`, `docker-compose.yml`), Render/Vercel deployment configs, `/api/transactions` router, and updated Vercel API rewrite destination URL.

---

## 2026-11-18

### [DOCS] UI/UX Guides & Design Token Refinements ✅
**Commits:** `341f9bc`, `3c71fd7` (`Ivannov-arch`)  
**Files added/updated:** `docs/UI_UX_GUIDE/*` (`7_Mistakes.md`, `Genius_Designer.md`, `UI_UX_from_zero.md`, `UI_UX_in_10_minutes.md`), `frontend/src/index.css`, `frontend/src/components/dashboard/{dashboard.css,dispatchPage.css,DashboardSidebar.jsx,DemandForecastingPage.jsx,InventoryFefoRiskPage.jsx,SalesLogPage.jsx}`
- Refined design tokens, modal `Escape` key escape hatches, and soft shadow hierarchy across dashboard pages.

### [FEAT] Dual-Weighted Spoilage Model & Hierarchical Gate (Option 1 + Option 2) ✅
**Commit:** `8686d95` (`Ivannov-arch`)  
**Files added/updated:** `src/ml/train_spoilage_dual_weighted.py`, `src/ml/spoilage.py`, `models/spoilage_classifier_dual_weighted.pkl`
- Implemented hierarchical Tier-2 gate (`Option 1`) and dual-weighted XGBoost training (`Option 2`) to balance `MODERATE` and `HIGH` recall.

---

## 2026-12-04

### [AUDIT] Person 4 Codebase & API Connectivity Audit ✅
**Deliverable:** `docs/PERSON_4_FIXING.md`  
Audited all Person 4 modules (`src/engine/`, `src/ingest/`, `database/`, `.env`) and their cross-module wiring with FastAPI (`backend/`), React/Vite (`frontend/`), and Person 5's dispatch/receiver configs. Documented 14 issues across Critical, High, Medium, and Phase 2 tiers.

---

### [FIX] Person 4 Critical Tier — Env, Schema, Receivers & `/api/recommend` 🔧
**Files updated:**
- `.env`, `.env.example`, `frontend/vite.config.js`: Added `VITE_SUPABASE_URL` & `VITE_SUPABASE_ANON_KEY`, configured `envDir: '..'` and `SUPABASE_URL`/`SUPABASE_KEY` fallbacks, and aligned `rowToSupabase()` `discount_percent` to `0–100` (`1 → 40`, `2 → 25`, `3 → 15`).
- `backend/config.py`, `backend/main.py`, `backend/routers/transactions.py`, `backend/routers/dispatch.py`: Added centralized `python-dotenv` loader and key alias resolution; added UTC `timestamp` to `simulation_events` inserts.
- `backend/routers/recommend.py`: Added missing `discount_fraction` to `POST /api/recommend` response and changed `total_surplus_volume` default from `100.0` to `0.0`.
- `database/schema.sql`, `database/seed_receivers.sql`, `database/migrate_person4_critical.sql`: Widened `batches.discount_percent` from `NUMERIC(5, 4)` to `NUMERIC(5, 2)`, added `DEFAULT NOW()` on `simulation_events.timestamp`, added `cold_storage` + `contact` on `receivers`, and aligned receiver seed IDs from `RCV-001`–`RCV-015` to `REC-01`–`REC-20` matching `data/processed/receivers_list.csv` and Person 5 routers.
- `src/engine/evaluate_inventory.py`, `data/processed/lots_routed.csv`, `output/lots_routed.csv`: Fixed stale `discount_percent` docstring (`0.0–100.0`) and regenerated `lots_routed.csv` from 990-row `lots_base.csv` (keeping Option B `is_surplus` behavior: 907 Dynamic Markdown, 83 Donation; `discount_percent` in `[15.0, 25.0, 100.0]`).

**Live Supabase DB Actions Verified:**
- Executed `database/migrate_person4_critical.sql` and `database/seed_receivers.sql` in Supabase SQL Editor.
- Identified and deleted 990 orphaned `CAN-*` duplicate rows from `public.batches` (0 references in `dispatch_log`/`simulation_events`), restoring `v_dashboard_summary` to **990** `LOT-*` batches.
- Verified `pytest tests/test_rule_engine.py -v` (**45/45 passed**) and `python src/ingest/upload_batches.py --dry-run` (**990 batches / 2,644 events validated**).

---

### [FIX] Person 4 High Tier — Supabase Service Wiring, Rule Parity & Key-Based Merge 🔧
**Files updated:**
- `backend/services/dashboard_service.py`, `backend/schemas/dashboard.py`: Wired `GET /api/dashboard/summary` to query Supabase `v_dashboard_summary` (plus expired batch kg) with local master fallback.
- `backend/services/batch_service.py`, `backend/schemas/batch.py`: Wired `get_batches()`, `get_batch_by_id()`, `save_batch_to_csv()`, `update_batch()`, and `delete_batch()` to Supabase `batches` (with local JSON/CSV fallback), and added `source: Optional[str] = None` to `BatchResponse` so FastAPI preserves `"source": "supabase_cloud"`.
- `backend/routers/dispatch.py`, `frontend/vite.config.js`, `frontend/src/components/dashboard/DispatchPage.jsx`: Added `GET /api/receivers` (reading active `receivers` from Supabase with fallback) and connected `DispatchPage.jsx` + OSRM receiver matching to live receivers.
- `src/engine/rule_engine.py`, `backend/routers/recommend.py`, `frontend/vite.config.js`, `frontend/src/components/dashboard/DashboardPage.jsx`, `frontend/src/components/dashboard/InventoryFefoRiskPage.jsx`: Set `discounted_price_myr = 0.0` for `Donation`/`Disposal`, aligned Python & JS `POST /api/recommend` responses with truthful top-level values + `markdown_preview` for UI cards, and added `store_id` default guard in `evaluate_lot_dataframe()`.
- `src/ingest/upload_batches.py`, `src/engine/evaluate_inventory.py`, `tests/test_rule_engine.py`: Replaced positional CSV merge in `transform_batches()` with key join on `lot_id == batch_id`, added `"Disposal"` to `validate_batches()` and `_print_report()`, and added 3 regression tests (`TestHighPriorityRegressions`).

**Verification:**
- `pytest tests/test_rule_engine.py -v`: **52/52 passed**.
- `python src/ingest/upload_batches.py --dry-run`: **990 canonical matches** and 2,644 events validated.
- Live `uvicorn backend.main:app --reload` check: `GET /api/batches` returned 200 batches from Supabase (`BatchResponse.source` added afterwards so `"source": "supabase_cloud"` is serialized).

---

### [FIX] Decision Making Alignment — Tier 0 `DTE < 0` Disposal & Tier 3 ML Override ✅
**Commit:** `92a1b09` (`Ivannov-arch`)  
**Files updated:** `src/engine/rule_engine.py`, `backend/routers/recommend.py`, `frontend/vite.config.js`, `frontend/src/components/dashboard/InventoryFefoRiskPage.jsx`, `tests/test_rule_engine.py`, `main.md`, `report/New_final_report.tex`
- **Tier 0 (`DTE < 0`) Food Safety Gate:** Updated `assign_route()` to route expired lots (`days_to_expiry < 0`) directly to `Disposal` (`channel="waste_compost"`, `0%` discount, `expected_value_myr=0.0`) instead of clamping to `0`, and excluded `DTE < 0` lots from the 30% donation surplus quota in `evaluate_lot_dataframe()`.
- **Tier 3 ML Early-Warning Override (`DTE > 3`):** Added optional `risk_label` parameter to `assign_route()` and `evaluate_lot_dataframe()`, forwarded from `InventoryFefoRiskPage.jsx` -> `/api/recommend` (`backend/routers/recommend.py` & `frontend/vite.config.js`), elevating `HIGH` to `25%` and `MODERATE` to `15%` proactive `Dynamic Markdown`.
- **Unit Tests:** Updated `DTE < 0` expectations to `Disposal` and added `TestMlEarlyWarningOverride` (`39` test methods / `49` parametrized test cases passing).
- **Report Sync:** Aligned `main.md` and `report/New_final_report.tex` with real Supabase table names (`batches`, `simulation_events`, `receivers`, `dispatch_log`, `cluster_results`), 4 active food banks (`1,670 kg` total + 20-partner directory reference), `channel='closed_ngo'`, and exact test count (`39` methods / `49` cases).

---

### [DOCS] Regenerate Corrected EDA Figures & Sync Report Statistical Tables ✅
**Commits:** `92a1b09`, `decd599` (`Ivannov-arch`)  
**Files added/updated:** `docs/figures/eda_fig{1,2,3,5,7}_*.png`, `report/figures/eda_fig{1,2,3,5,7}_*.png`, `report/New_final_report.tex`, `main.md`
- Regenerated 5 corrected EDA figures directly from `7_perishable_goods_cleaned.csv` and `11_food_waste_archive_cleaned.csv` (replacing legacy `spoilage_risk`/SMOTE plots):
  - `eda_fig1_risk_distribution.png`: `LOW 38,130 (42.42%)`, `MODERATE 14,710 (16.37%)`, `HIGH 37,040 (41.21%)` (no SMOTE).
  - `eda_fig2_dte_boxplot.png`: Median `days_until_expiry` (`LOW 6d`, `MODERATE 4d`, `HIGH 5d`).
  - `eda_fig3_risk_heatmap.png`: `waste_pct`-derived category risk (`Frozen_Meals HIGH 63.2%`, `Beverages 42.0%`, `Meat 40.9%`, `Seafood 40.3%`).
  - `eda_fig7_correlation_heatmap.png`: Pearson correlations against `waste_pct` (`stock_pressure +0.52`, `days_until_expiry +0.38`, `storage_temp -0.33`, `spoilage_sensitivity -0.25`, `daily_demand -0.22`).
  - `eda_fig5_vehicle_tier_donut.png`: Actual `Waste_Quantity` fleet tiers (`Motorcycle <=25 kg: 96.8% / 7,740`, `Cargo Van 25–200 kg: 3.1% / 247`, `Heavy Truck >200 kg: 0.2% / 13`).
- Updated Section 2.4 (`waste_pct` category/DTE/correlation prose & tables) and Section 5.1.2 confusion matrix text (`1,969` MODERATE / `1,507` LOW) in `report/New_final_report.tex` and `main.md`. *(Note: `report/main.pdf` still requires LaTeX recompilation in Overleaf/MiKTeX.)*

---

## 2026-12-19

### [FIX] Person 4 Post-`dc9409f` Alignment — Ranks 1–7 (`P4-REG-01` through `P4-DB-05`) ✅
**Checklist:** `docs/PERSON_4_FIXING.md` (re-ranked after commit `dc9409f`)  
**Files updated/added:**
- `backend/services/batch_service.py`, `frontend/vite.config.js`, `scripts/seed_supabase_batches.js`: Standardized `batches.discount_percent` back to **`0.00–100.00`** (`NUMERIC(5, 2)`) across all Supabase sync writers (fixing the `0–1` fraction regression from `dc9409f`).
- `scripts/seed_supabase_batches.js`: Guarded destructive stale-row deletion behind `--prune` (preventing accidental wipe of the 990-row `batches` table down to 59 rows), added `--dry-run`, and aligned seeding with `rule_engine.py` (FEFO order, ML risk overrides, 30% donation quota cap).
- `backend/services/batch_service.py`: Added Supabase fallback (`_fetch_supabase_batch_raw`, `_apply_batch_updates`) to `update_batch()` and `delete_batch()` for batches absent from 59-row `inventory_master.json`, plus `_sync_csv_mutation()` (writes only on actual row changes with `\n` line endings).
- `src/ingest/upload_batches.py`, `backend/routers/dispatch.py`, `database/schema.sql`: Added `--refresh-dates` to shift `lots_routed.csv` expiry dates relative to today; added bulk `dispatch_log` (`dispatch_log.csv`) and optional `cluster_results` (`--clusters`) loaders; validated `batch_id`/`receiver_id` in `POST /api/dispatch` and documented `'dispatched'` in `schema.sql`.
- `src/engine/dosm_lookup.py` *(new)*, `src/engine/rule_engine.py`, `src/ingest/upload_batches.py`: Added DOSM PriceCatcher MYR median lookup (`339` `item_code` medians from `11_pricecatcher_cleaned.csv`, returning `None` gracefully until `lookup_item.csv`/`item.parquet` is added) and wired optional `market_price_myr` into `assign_route()` and batch ingestion.
- `database/README.md`: Replaced hardcoded old project ID/keys, wrong `receivers` column names, and broken `d:/hahaha/...` paths with `.env` references and accurate `schema.sql` / `upload_batches.py` documentation.

**Verification & Live Supabase Sync:**
- `pytest -q`: **61 passed** (`12.02s`); `node --check` passed on `vite.config.js` & `seed_supabase_batches.js`.
- Live upload (`python src/ingest/upload_batches.py --refresh-dates`): **990** `batches` (`Donation: 83`, `Dynamic Markdown: 907`), **2,644** `simulation_events`, and **1** `dispatch_log` row (`DSP-MWNSQRRZ`) upserted to Supabase with zero errors.
