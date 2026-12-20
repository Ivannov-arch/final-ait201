# FreshGuard — Dynamic Food Clearing House Platform (AIT-201)

**AIT-201 Applied Machine Learning · Final Assessment (Group L)**

FreshGuard is an end-to-end machine learning and decision-support platform designed for Malaysian grocery retail. It helps store managers act before perishable stock spoils by combining **spoilage risk classification**, **3-day demand forecasting**, **cargo-weight estimation**, **4-tier Food Act 1983 clearance rules**, and **OSRM cold-chain food-bank routing**.

---

## Team Members (Group L)

| No. | Student ID | Name | Role |
|---|---|---|---|
| 1 | `AIT2509135` | Jeffrey Khang | Dataset Quality & Localization |
| 2 | `AIT2509159` | Tatang Ivannov Kennedy | Tech Lead & Spoilage Risk ML (Module 1) |
| 3 | `AIT2509153` | Lucylynne P. Razalie | Demand Forecaster (Module 2) & FastAPI Backend |
| 4 | `AIT2509133` | Matthew Jeremy | Data Architect, Canonical ETL & Simulation |
| 5 | `AIT2509152` | Phang Evan Christian | 4-Tier Rule Engine & Supabase Cloud Database |
| 6 | `AIT2509132` | Himawan Muhammad Raoul Krisna | Cargo Weight ML (Module 3) & OSRM Dispatch |
| 7 | `AIT2509141` | Ryanto Luhur | Frontend, GIS & Visual Experience Lead |

---

## How the Project Works

1. **Data Cleaning & Canonical ETL (`scripts/clean_datasets.py`, `src/etl/`)**
   - Cleans raw retail, perishable receipt, M5 sales, food-waste, and DOSM PriceCatcher datasets.
   - Generates `990` validated store lots (`data/processed/lots_base.csv`) under 7 Golden Rules and simulates `2,644` store lifecycle events (`simulation_events.csv`) across 4 Klang Valley stores.

2. **Three Machine Learning Modules (`src/ml/`, `models/`)**
   - **Module 1 — Spoilage Risk Classifier:** Dual-Weighted XGBoost (`models/spoilage_classifier_final.pkl`, `src/ml/spoilage.py`) trained on `89,880` receipts using 19 dock-observable features (`0.6021` Macro F1, `60.06%` MODERATE recall).
   - **Module 2 — 3-Day Demand Forecaster:** Three direct LightGBM horizon models (`models/demand_forecast_day_1.pkl`, `_day_2.pkl`, `_day_3.pkl`) trained on `1,273,104` daily records (`12.48%–13.22%` test WAPE), disaggregated to SKU lots by stock share.
   - **Module 3 — Cargo Weight Regressor & Smart Dispatch:** XGBoost Regressor (`models/dispatch_cargo_estimator.pkl`, `src/ml/dispatch_estimator.py`) (`R² = 95.45%`, `RMSE = 3.729 kg`) with 3-tier fleet sizing, cold-chain filtering (`< 10°C`), and OSRM routing across 20 Klang Valley NGOs.

3. **4-Tier Rule Engine & Food Safety Gate (`src/engine/rule_engine.py`)**
   - **Tier 0 (`DTE < 0`):** Enforces Food Act 1983 by locking retail/markdown and routing expired lots to bio-waste disposal.
   - **Tier 1 (`DTE <= 1`):** Prioritizes closed NGO donation capped at `30%` of store surplus (overflow redirects to `50%` clearance).
   - **Tier 2 (`1 < DTE <= 3`):** Applies stepped markdowns (`15%` at `DTE = 3`, `25%` at `DTE = 2`).
   - **Tier 3 (`DTE > 3`):** Keeps full price unless stock exceeds 3-day demand (`15%`) or ML flags `MODERATE`/`HIGH` risk (`15%–25%`).

4. **Cloud Database, API & Operations Console (`backend/`, `database/`, `frontend/`)**
   - **Supabase PostgreSQL (`database/schema.sql`):** 5 tables (`batches`, `simulation_events`, `receivers`, `dispatch_log`, `cluster_results`) and `v_dashboard_summary` with Row Level Security.
   - **FastAPI Backend (`backend/main.py`):** 6 API routers serving ML predictions, recommendations, dispatch routes, transactions, and KPI summaries.
   - **React + Vite Console (`frontend/`):** 5 operational views (FEFO Inventory, OSRM Dispatch Map, 3-Day Forecast, POS Sales Log, KPI Dashboard) with a built-in `localApiPlugin` middleware (`frontend/vite.config.js`) that bridges directly to `src/ml/spoilage_bridge.py` and local JSON data when offline.

---

## Requirements

- **Python:** 3.10+ (dependencies in [requirements.txt](requirements.txt): `numpy`, `pandas`, `pyarrow`, `joblib`, `scikit-learn`, `lightgbm`, `xgboost`, `fastapi`, `uvicorn`, `pydantic`, `requests`, `python-dotenv`, `supabase`, `matplotlib`, `seaborn`, `ipykernel`)
- **Node.js:** 18+ & npm (frontend dependencies in [frontend/package.json](frontend/package.json): React 18, Vite 5, Leaflet, GSAP, `@supabase/supabase-js`)
- **Optional Environment Variables (`.env`):** `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` *(if omitted or offline, the app falls back to `data/processed/*.json`)*.

---

## How to Run

### 1. Setup Python Environment
```bash
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Run the Web Console (Frontend + Local ML Bridge)
```bash
cd frontend
npm install
npm run dev
```
Open **`http://localhost:5173`** in your browser. The Vite middleware automatically spawns `src/ml/spoilage_bridge.py` for live XGBoost spoilage scoring.

### 3. Run the FastAPI Backend (Optional / Full API Server)
From the repository root (with `.venv` active):
```bash
uvicorn backend.main:app --reload --port 8000
```
Interactive Swagger API docs are available at **`http://localhost:8000/docs`**.

### 4. Run Automated Tests
From the repository root (with `.venv` active):
```bash
pytest
```
Runs the test suite in `tests/` (61 tests total, including 52 rule-engine checks in `tests/test_rule_engine.py`).

---

## Project Structure & Further Docs

- `backend/` — FastAPI server, routers, and business services
- `frontend/` — React + Vite operations console and local API/ML bridge
- `src/` — ETL scripts (`src/etl/`), ML inference & training (`src/ml/`), and 4-tier rule engine (`src/engine/`)
- `models/` — Serialized `.pkl` models for spoilage, demand forecasting, and cargo weight
- `data/processed/` — Cleaned datasets, `lots_base.csv`, `receivers_list.csv`, and runtime JSON stores
- `database/` — Supabase SQL schema, seed scripts, and [database/README.md](database/README.md)
- `docs/` — [PEMBAGIAN_TUGAS.md](docs/PEMBAGIAN_TUGAS.md), [FORECAST_CARA_KERJA.md](docs/FORECAST_CARA_KERJA.md), and audit reports
- `tests/` — Automated `pytest` suite
