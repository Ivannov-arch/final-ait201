# Person 4 Fixing Plan — Business Logic, Rule Engine, API & Supabase Cloud DB

> **Scope:** Audit of all issues in **Person 4's** deliverables (`src/engine/`, `src/ingest/`, `database/`, `tests/test_rule_engine.py`, `.env`) and every cross-module integration point with **Person 0** (DOSM), **Person 2** (FastAPI `backend/`), **Person 3** (ETL CSVs), **Person 5** (OSRM Dispatch & Receivers), and **Person 6** (React Frontend & Vite Middleware).  
> **Reference Spec:** [`docs/PEMBAGIAN_TUGAS.md`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/docs/PEMBAGIAN_TUGAS.md#L113-L126) · [`docs/BUSINESS_LOGIC_EXECUTION_PLAN_PERSON4.md`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/docs/BUSINESS_LOGIC_EXECUTION_PLAN_PERSON4.md)

---

## Summary Matrix

| ID | Severity | Area | Problem Summary | Correlated Files Affected |
|---|---|---|---|---|
| **P4-API-01** | 🔴 Critical | Env & Vite/Browser Sync | Missing `VITE_SUPABASE_URL` & `VITE_SUPABASE_ANON_KEY` silently disables Supabase in browser + Vite middleware | `.env`, `frontend/src/services/supabase.js`, `frontend/vite.config.js` |
| **P4-DB-01** | 🔴 Critical | Schema Type Overflow | `batches.discount_percent` is `NUMERIC(5, 4)` (max `9.9999`), but `rule_engine.py` outputs `0.0–100.0` (e.g. `15.0`, `40.0`, `100.0`) | `database/schema.sql`, `src/engine/rule_engine.py`, `src/ingest/upload_batches.py`, `frontend/vite.config.js` |
| **P4-DB-02** | 🔴 Critical | Foreign Key Mismatch | `seed_receivers.sql` uses `RCV-001`–`RCV-015`, while backend/frontend/CSV dispatch code uses `REC-01`–`REC-04` (`dispatch_log` FK fails) | `database/seed_receivers.sql`, `database/schema.sql`, `backend/routers/dispatch.py`, `frontend/vite.config.js`, `frontend/src/components/dashboard/DispatchPage.jsx`, `DispatchRouteMap.jsx`, `data/processed/receivers_list.csv` |
| **P4-RE-01** | 🔴 Critical | FastAPI Contract Bug | `POST /api/recommend` in FastAPI omits `discount_fraction`, causing `DashboardPage.jsx` to fall back to `0.30` | `backend/routers/recommend.py`, `frontend/src/components/dashboard/DashboardPage.jsx`, `frontend/vite.config.js` |
| **P4-API-02** | 🔴 Critical | FastAPI Env Loading | `backend/` never calls `load_dotenv()`, so FastAPI Supabase writes get empty URL/keys in local runs | `backend/main.py`, `backend/routers/transactions.py`, `backend/routers/dispatch.py`, `render.yaml`, `docker-compose.yml` |
| **P4-API-03** | 🟠 High | Disconnected FastAPI Services | `batch_service.py` and `dashboard_service.py` only read local JSON/CSV; `v_dashboard_summary` and `receivers` table are never queried | `backend/services/batch_service.py`, `backend/services/dashboard_service.py`, `frontend/src/components/dashboard/DispatchPage.jsx` |
| **P4-DB-04** | 🟠 High | `NOT NULL` Insert Failure | FastAPI `transactions.py` & `dispatch.py` insert into `simulation_events` without `timestamp`, violating `TIMESTAMPTZ NOT NULL` | `database/schema.sql`, `backend/routers/transactions.py`, `backend/routers/dispatch.py` |
| **P4-RE-02** | 🟠 High | Python vs JS Rule Drift | Python `rule_engine.py` vs JS `vite.config.js` disagree on `dte < 0`, markdown tiers (`0.35/0.20` vs `0.25/0.15`), and `Donation` discount/value | `src/engine/rule_engine.py`, `frontend/vite.config.js`, `tests/test_rule_engine.py` |
| **P4-RE-03** | 🟠 High | Positional CSV Merge Bug | `upload_batches.py` merges `lots_routed.csv` & `canonical_batch_table.csv` by row index instead of `lot_id == batch_id` | `src/ingest/upload_batches.py`, `src/engine/evaluate_inventory.py`, `src/engine/rule_engine.py` |
| **P4-DB-03** | 🟡 Medium | Enum/Status Drift | `dispatch_log.status` and `simulation_events.event_type` values differ across SQL comments, Python, JS, and `database/README.md` | `database/schema.sql`, `database/README.md`, `backend/routers/dispatch.py`, `backend/routers/transactions.py`, `frontend/vite.config.js`, `src/ingest/upload_batches.py` |
| **P4-DB-05** | 🟡 Medium | Docs & Project Ref Drift | Docs hardcode old Supabase project `sccsbjlmpxjligwckqpp` and wrong `receivers` column names, while `.env` points to `ixkmbmequacygqodlugu` | `.env`, `database/README.md`, `docs/PEMBAGIAN_TUGAS.md`, `docs/BUSINESS_LOGIC_EXECUTION_PLAN_PERSON4.md` |
| **P4-RE-04** | 🟡 Medium | Missing DOSM Integration | `rule_engine.py` does not read DOSM PriceCatcher MYR market prices (`item.parquet` missing; `market_price_myr` always `NULL`) | `src/engine/rule_engine.py`, `src/ingest/upload_batches.py`, `data/processed/11_pricecatcher_cleaned.csv` |
| **P4-ING-01** | 🟡 Medium | Incomplete Ingestion & Duplicate Seeder | No loader for `dispatch_log` / `cluster_results`; `scripts/seed_supabase_batches.js` uses naive DTE heuristic instead of `rule_engine.py` | `src/ingest/upload_batches.py`, `scripts/seed_supabase_batches.js` |
| **P4-RE-05** | 🔵 Phase 2 | Upgrade Scope Pending | ReFED 10-destination surplus pathways (animal feed, compost, B2B wholesale) not yet in `rule_engine.py` | `src/engine/rule_engine.py`, `docs/PEMBAGIAN_TUGAS.md` |

---

## Detailed Problems & Correlated Fixes

### 1. Environment & Supabase Connectivity

#### P4-API-01 · Missing `VITE_*` Env Vars Silently Disables Supabase in Browser & Vite Middleware
* **Where:**
  * [`frontend/src/services/supabase.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/src/services/supabase.js#L4-L9) reads `import.meta.env.VITE_SUPABASE_URL` and `import.meta.env.VITE_SUPABASE_ANON_KEY`.
  * [`frontend/vite.config.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/vite.config.js#L366-L367) reads `getEnvKey('VITE_SUPABASE_URL')` and `getEnvKey('SUPABASE_SERVICE_ROLE_KEY')`.
  * Root [`.env`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/.env#L9-L31) defines `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `NEXT_PUBLIC_SUPABASE_URL`, and `NEXT_PUBLIC_SUPABASE_ANON_KEY` — **no `VITE_SUPABASE_URL` or `VITE_SUPABASE_ANON_KEY`**, and no `frontend/.env` exists.
* **Impact on other code:**
  * Because Vite runs with root `frontend/`, `import.meta.env.VITE_SUPABASE_*` is `undefined`, so `supabase` is `null`. [`DashboardPage.jsx`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/src/components/dashboard/DashboardPage.jsx#L37-L64) skips Supabase and always falls back to `/api/batches`.
  * In `vite.config.js`, `SUPABASE_URL` resolves to `''`, so [`syncToSupabase()`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/vite.config.js#L440-L475), `POST /api/transactions` (line 762), `POST /api/dispatch` (line 996), and `GET /api/forecast/products` (line 1061) all skip Supabase silently.
* **Correlated Fix:**
  1. Add `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` to root `.env` and [`.env.example`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/.env.example) (replacing unused `NEXT_PUBLIC_*` placeholders or keeping both if needed).
  2. In [`frontend/vite.config.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/vite.config.js#L1359-L1361), set `envDir: '..'` inside `defineConfig(...)` so Vite loads root `.env` into `import.meta.env.VITE_*` automatically without duplicating `.env` into `frontend/`.
  3. Update `getEnvKey` usage in `vite.config.js` line 366 to `getEnvKey('VITE_SUPABASE_URL') || getEnvKey('SUPABASE_URL')`.
  4. Ensure production hosting (Vercel) also sets `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` in project environment settings.

---

#### P4-API-02 · FastAPI `backend/` Never Loads `.env` & Has Env Key Name Mismatch
* **Where:**
  * [`backend/routers/transactions.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/routers/transactions.py#L16-L17) and [`backend/routers/dispatch.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/routers/dispatch.py#L189-L190) call `os.getenv(...)` without `load_dotenv()`.
  * [`render.yaml`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/render.yaml#L11-L13) and [`docker-compose.yml`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/docker-compose.yml#L13-L14) pass `SUPABASE_KEY`, whereas `.env` and [`upload_batches.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/ingest/upload_batches.py#L349-L355) use `SUPABASE_SERVICE_ROLE_KEY`.
* **Correlated Fix:**
  1. Create a shared `backend/config.py` that calls `dotenv.load_dotenv()` once on startup and resolves:
     * `SUPABASE_URL`: `SUPABASE_URL` → `VITE_SUPABASE_URL`
     * `SUPABASE_SERVICE_KEY`: `SUPABASE_SERVICE_ROLE_KEY` → `SUPABASE_KEY` → `SUPABASE_ANON_KEY` → `VITE_SUPABASE_ANON_KEY`
  2. Import `backend/config.py` in `backend/main.py`, `transactions.py`, `dispatch.py`, `batch_service.py`, and `dashboard_service.py`.

---

#### P4-API-03 · FastAPI `batch_service.py`, `dashboard_service.py`, and `DispatchPage.jsx` Bypass Supabase
* **Where:**
  * [`backend/services/batch_service.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/services/batch_service.py#L225-L473): `get_batches()`, `get_batch_by_id()`, `save_batch_to_csv()`, `update_batch()`, and `delete_batch()` only read/write `data/processed/inventory_master.json` & `.csv`. Note that [`vercel.json`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/vercel.json#L5-L9) routes `/api/:path*` to FastAPI in production, meaning deployed CRUD mutations never reach Supabase.
  * [`backend/services/dashboard_service.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/services/dashboard_service.py#L10-L59): ignores [`v_dashboard_summary`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/schema.sql#L200-L229) and computes hardcoded `at_risk_qty * 0.85` / `0.15` from local JSON/CSV.
  * [`frontend/src/components/dashboard/DispatchPage.jsx`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/src/components/dashboard/DispatchPage.jsx#L11-L75): uses hardcoded `DEFAULT_RECEIVERS` instead of querying Supabase `receivers`.
* **Correlated Fix:**
  1. Add a Supabase REST helper (matching [`forecast_service.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/forecasting/forecast_service.py#L118-L135)) in `batch_service.py` so `POST`/`PATCH`/`DELETE` sync to Supabase `batches` (with local JSON/CSV fallback) and `GET /api/batches` prefers Supabase when configured.
  2. Update `dashboard_service.py` (`GET /api/dashboard/summary`) to query `GET /rest/v1/v_dashboard_summary?select=*` from Supabase first and enrich with local fallback only when Supabase is unreachable.
  3. Add `GET /api/receivers` in `backend/routers/dispatch.py` (reading from Supabase `receivers` with fallback to `RECEIVERS`) and fetch it from `DispatchPage.jsx` / `DispatchRouteMap.jsx`.

---

### 2. PostgreSQL Schema & Seed Data Alignment (`database/`)

#### P4-DB-01 · `batches.discount_percent NUMERIC(5, 4)` Overflows on `rule_engine.py` Values
* **Where:**
  * [`database/schema.sql`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/schema.sql#L57): `discount_percent NUMERIC(5, 4) DEFAULT 0.0000` (maximum storable value is `9.9999`).
  * [`src/engine/rule_engine.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/engine/rule_engine.py#L256-L257): returns `discount_percent` as `0.0–100.0` (e.g. `15.0`, `25.0`, `40.0`, `50.0`, `100.0`) and `discount_fraction` as `0.0–1.0`.
  * [`src/ingest/upload_batches.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/ingest/upload_batches.py#L150) reads `lots_routed.csv` and sends `discount_percent` (`15.0`, `25.0`, `100.0`) straight to Supabase — which fails `NUMERIC(5, 4)` with PostgreSQL `numeric field overflow`!
  * [`frontend/vite.config.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/vite.config.js#L387-L431) (`rowToSupabase`) stores a fraction (`0.20`, `0.35`), whereas `/api/recommend` (line 1326) returns `0–100`.
  * [`src/engine/evaluate_inventory.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/engine/evaluate_inventory.py#L18) docstring still claims `0.0–1.0`.
* **Correlated Fix:**
  1. Alter [`database/schema.sql`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/schema.sql#L57) (and run migration SQL in Supabase):
     ```sql
     ALTER TABLE public.batches
       ALTER COLUMN discount_percent TYPE NUMERIC(5, 2);
     ```
     Store `discount_percent` consistently as **`0.00–100.00`** everywhere (`rule_engine.py`, `lots_routed.csv`, `upload_batches.py`, `vite.config.js`, and Supabase `batches`).
  2. Update `rowToSupabase()` in [`frontend/vite.config.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/vite.config.js#L390-L431) to store `discount_percent` in `0–100` (`15`, `25`, `40`, `100`) instead of `0.20` / `0.35`.
  3. Fix the stale docstring in `evaluate_inventory.py` line 18 to `0.0–100.0`.

---

#### P4-DB-02 · `receivers` ID & Schema Mismatch (`RCV-001..015` vs `REC-01..04`) Breaks `dispatch_log` FK
* **Where:**
  * [`database/seed_receivers.sql`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/seed_receivers.sql#L19-L158) seeds 15 rows with IDs `RCV-001`–`RCV-015` and has no `cold_storage` column.
  * [`backend/routers/dispatch.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/routers/dispatch.py#L27-L72), [`frontend/vite.config.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/vite.config.js#L844-L849), [`DispatchPage.jsx`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/src/components/dashboard/DispatchPage.jsx#L11), [`DispatchRouteMap.jsx`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/src/components/dashboard/DispatchRouteMap.jsx#L41-L78), and [`data/processed/receivers_list.csv`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/data/processed/receivers_list.csv) all use `REC-01`–`REC-04` (and `REC-01`–`REC-20` in CSV) with `cold_storage` boolean and `contact`.
  * [`database/schema.sql`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/schema.sql#L153-L155) enforces `dispatch_log.receiver_id REFERENCES public.receivers(receiver_id) ON DELETE RESTRICT`. Posting `REC-01` from `dispatch.py` or `vite.config.js` fails the FK check.
* **Correlated Fix:**
  1. Add `cold_storage BOOLEAN DEFAULT FALSE` and `contact VARCHAR(64)` to `public.receivers` in [`database/schema.sql`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/schema.sql#L117-L137).
  2. Update [`database/seed_receivers.sql`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/seed_receivers.sql) to seed all 20 receivers from `data/processed/receivers_list.csv` using canonical IDs **`REC-01`–`REC-20`**, ensuring `REC-01`–`REC-04` match the exact names, coordinates, `cold_storage`, and `accepted_categories` used by Person 5 (`dispatch.py` & `DispatchRouteMap.jsx`).

---

#### P4-DB-03 & P4-DB-04 · `simulation_events.timestamp` Omitted & Event/Status Enums Drift
* **Where:**
  * [`database/schema.sql`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/schema.sql#L99): `timestamp TIMESTAMPTZ NOT NULL` has no `DEFAULT NOW()`.
  * [`backend/routers/transactions.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/routers/transactions.py#L53-L69) and [`backend/routers/dispatch.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/routers/dispatch.py#L206-L218) omit `timestamp` when POSTing to `simulation_events`.
  * `dispatch_log.status`: `schema.sql` comments `'SCHEDULED' | 'IN_TRANSIT' | 'DELIVERED' | 'CANCELLED'`, whereas `dispatch.py` (line 185) and `vite.config.js` (line 976) insert `'dispatched'`.
  * `simulation_events.event_type`: `schema.sql` lists `'received' | 'active_fefo' | 'markdown' | 'dispatched' | 'wasted'`, `upload_batches.py` (line 226) adds `'sale'`, and `database/README.md` (line 190) lists `'sale', 'donation', 'markdown', 'audit'`.
* **Correlated Fix:**
  1. In `schema.sql`, set `timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW()` on `simulation_events`, and explicitly include `timestamp` (UTC ISO-8601) in `transactions.py` and `dispatch.py`.
  2. Standardize `dispatch_log.status` (e.g., accept `'DISPATCHED'` / `'SCHEDULED'` / `'IN_TRANSIT'` / `'DELIVERED'` / `'CANCELLED'` or update `dispatch.py` & `vite.config.js` to `'SCHEDULED'` / `'DELIVERED'`) and unify `simulation_events.event_type` across `schema.sql`, `upload_batches.py`, `transactions.py`, and `database/README.md`.

---

#### P4-DB-05 · Documentation & Supabase Project Reference Drift
* **Where:**
  * [`database/README.md`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/database/README.md#L12-L14), [`docs/PEMBAGIAN_TUGAS.md`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/docs/PEMBAGIAN_TUGAS.md#L123), and [`docs/BUSINESS_LOGIC_EXECUTION_PLAN_PERSON4.md`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/docs/BUSINESS_LOGIC_EXECUTION_PLAN_PERSON4.md) reference `sccsbjlmpxjligwckqpp.supabase.co`, whereas [`.env`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/.env#L9) points to `ixkmbmequacygqodlugu.supabase.co`.
  * `database/README.md` lines 182–184 also list non-existent columns (`latitude`, `longitude`, `daily_capacity_kg`, `contact_phone`) instead of `schema.sql`'s `lat`, `lng`, `capacity`, `accepted_categories`.
* **Correlated Fix:** Update `database/README.md` to match `schema.sql` column names, remove hardcoded keys/project URLs in favor of `.env` variable names, and verify the active project (`ixkmbmequacygqodlugu`) has `schema.sql`, the `NUMERIC(5, 2)` fix, `seed_receivers.sql`, and `upload_batches.py` applied.

---

### 3. Rule Engine & Cross-Stack Parity (`src/engine/`)

#### P4-RE-01 · FastAPI `POST /api/recommend` Missing `discount_fraction` & Wrong Quota Default
* **Where:**
  * [`backend/routers/recommend.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/backend/routers/recommend.py#L24-L49) returns `discount_percent` (`0–100`) without `discount_fraction` (`0–1`), and defaults `total_surplus_volume` to `100.0` (forcing the 30% cap even on single-lot calls where caller omitted store totals).
  * [`frontend/src/components/dashboard/DashboardPage.jsx`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/src/components/dashboard/DashboardPage.jsx#L168) reads `ruleDecision?.discount_fraction ?? 0.30`.
* **Correlated Fix:**
  1. Add `"discount_fraction": decision.get("discount_fraction")` to `recommend_action()`'s return dict in `backend/routers/recommend.py`.
  2. Change `total_surplus_volume` default in `recommend.py` line 28 from `100.0` to `0.0` (matching `assign_route()`'s optional quota semantics and [`InventoryFefoRiskPage.jsx`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/src/components/dashboard/InventoryFefoRiskPage.jsx#L413)).

---

#### P4-RE-02 · Python `rule_engine.py` vs JS `vite.config.js` Behavior Divergence
* **Where:**
  1. **Expired stock (`dte < 0`):** [`vite.config.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/vite.config.js#L1286-L1289) routes `dte < 0` to `recommended_route: "Disposal"`, `channel: "waste_compost"`, `discount_percent: 0`. Python [`rule_engine.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/engine/rule_engine.py#L111) clamps `dte = max(int(days_to_expiry), 0)`, routing already-expired food to `"Donation"`. *(Note: [`tests/test_rule_engine.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/tests/test_rule_engine.py#L431-L444) currently asserts `dte in [-1, -5]` routes to `Donation` or `Dynamic Markdown`.)*
  2. **Markdown tiers in `rowToSupabase()`:** [`vite.config.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/vite.config.js#L399) uses `0.35` (`dte <= 2`) and `0.20` (`dte == 3`), disagreeing with `MARKDOWN_TIERS = {3: 0.15, 2: 0.25, 1: 0.40}` in `rule_engine.py`.
  3. **Donation preview fields:** `vite.config.js` `/api/recommend` (lines 1320–1329) returns the 40% markdown preview in `discount_percent` / `discounted_price_myr` / `expected_value_myr` even when `recommended_route === 'Donation'`, whereas Python returns `100.0` / `0.0` / `0.0`.
* **Correlated Fix:**
  1. Decide & lock one canonical policy for `dte < 0`: route expired food to `"Disposal"` (`channel="waste_compost"`, `discount=0.0`, `expected_value=0.0`) in both `rule_engine.py` and `vite.config.js` (and update `TestDefensiveFallback` in `tests/test_rule_engine.py` + `upload_batches.py` `validate_batches()` allowed routes to include `"Disposal"`).
  2. Align `rowToSupabase()` in `vite.config.js` to `MARKDOWN_TIERS` (`1 -> 40%`, `2 -> 25%`, `3 -> 15%`).
  3. Add optional `markdown_preview: { discount_percent, discounted_price_myr, expected_value_myr }` in both `recommend.py` and `vite.config.js` so `discount_percent` / `expected_value_myr` stay truthful (`100%` / `0.0` for `Donation`) while [`InventoryFefoRiskPage.jsx`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/frontend/src/components/dashboard/InventoryFefoRiskPage.jsx#L1754-L1777) still renders the alternative markdown card accurately.

---

#### P4-RE-03 · `upload_batches.py` Positional Merge Risk & `evaluate_lot_dataframe()` Missing-Column Guard
* **Where:**
  * [`src/ingest/upload_batches.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/ingest/upload_batches.py#L95-L103) merges `canonical_batch_table.csv` onto `lots_routed.csv` by **positional index** (`reset_index(drop=True)` + `lots[col] = can[col]`) instead of joining on `lot_id == batch_id`.
  * Meanwhile [`src/engine/evaluate_inventory.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/engine/evaluate_inventory.py#L56-L57) defaults `--input` to `inventory_master.csv` (~60 rows) when it exists, vs 990 rows in `canonical_batch_table.csv`. Re-running `evaluate_inventory.py` then `upload_batches.py` would silently assign wrong `product_id`, `risk_label`, `demand_forecast_3d`, and `waste_risk_score` values!
  * [`src/engine/rule_engine.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/engine/rule_engine.py#L318) runs `.groupby("store_id")` without checking if `store_id` exists in `result_df`.
* **Correlated Fix:**
  1. In `upload_batches.py` (`transform_batches`), replace positional assignment with `lots.merge(can, left_on="lot_id", right_on="batch_id", how="left")` and fill defaults for unmatched IDs.
  2. In `rule_engine.py` (`evaluate_lot_dataframe`), default `result_df["store_id"] = "MY-KL-001"` if `"store_id"` is absent before `groupby("store_id")`.

---

#### P4-RE-04 · Missing DOSM PriceCatcher MYR Reference Lookup
* **Where:**
  * [`docs/PEMBAGIAN_TUGAS.md`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/docs/PEMBAGIAN_TUGAS.md#L115) requires reading MYR commodity reference prices from Person 0's DOSM files.
  * [`data/processed/11_pricecatcher_cleaned.csv`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/data/processed/11_pricecatcher_cleaned.csv) exists (`date`, `premise_code`, `item_code`, `price`), but `item.parquet` (mapping `item_code` to item names/units) is missing from `data/`.
  * `assign_route()` has no `market_price_myr` input, and [`upload_batches.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/ingest/upload_batches.py#L160) hardcodes `"market_price_myr": None`.
* **Correlated Fix:**
  1. Coordinate with Person 0 to add `item.parquet` (or a curated `product_to_dosm_item.json` mapping) in `data/`.
  2. Add a lookup helper (e.g., `src/engine/dosm_lookup.py`) computing median MYR price per item from `11_pricecatcher_cleaned.parquet`, pass optional `market_price_myr` into `assign_route()` to cap/benchmark retail markdowns, and populate `market_price_myr` in `upload_batches.py`.

---

#### P4-ING-01 · Incomplete Table Loaders & Conflicting JS Seeder
* **Where:**
  * [`src/ingest/upload_batches.py`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/src/ingest/upload_batches.py) only uploads `batches` and `simulation_events` (not `dispatch_log` from `data/processed/dispatch_log.csv` or `cluster_results`).
  * [`scripts/seed_supabase_batches.js`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/scripts/seed_supabase_batches.js#L50-L72) seeds `inventory_master.json` using a hardcoded DTE heuristic instead of `rule_engine.py` / `lots_routed.csv` or Person 1's XGBoost risk predictions.
* **Correlated Fix:**
  1. Add optional `--dispatch-log` / `--clusters` flags to `upload_batches.py` (with `on_conflict="dispatch_id"`).
  2. Update `scripts/seed_supabase_batches.js` to call `/api/recommend` (or read pre-scored `lots_routed.csv` / ML risk from `/api/batches`) instead of overwriting Supabase with a simplistic DTE heuristic.

---

#### P4-RE-05 · Phase 2 Upgrade: ReFED 10-Destination Pathways (Goal 6 Full)
* **Where:** [`docs/PEMBAGIAN_TUGAS.md`](file:///c:/Users/evanc/Favorites/Projects/Applied%20Machine%20Learning%20Final/final-ait201/docs/PEMBAGIAN_TUGAS.md#L57) assigns Person 4 the Phase 2 expansion from 3 Base routes to ReFED 10-destination routing (e.g., Donations, Upcycling, Animal Feed, Composting, Anaerobic Digestion, B2B Wholesale).
* **Correlated Fix:** Extend `src/engine/rule_engine.py` with a Phase 2 mode/helper (e.g., `include_refed_pathways: bool = False`) that maps non-human-edible or category-specific overflow (produce/bakery → `Animal Feed` / `Composting`, bulk safe surplus → `B2B Wholesale`) without breaking the Base 3-route API or `tests/test_rule_engine.py`.

---

## Recommended Fix Execution Order

1. **Fix Env & Vite Config (`P4-API-01`, `P4-API-02`)** — gets live Supabase reads/writes working immediately in local Vite dev, Vite middleware, and FastAPI.
2. **Fix Schema & Receiver IDs (`P4-DB-01`, `P4-DB-02`, `P4-DB-04`, `P4-DB-03`)** — prevents `numeric field overflow`, FK violations on `dispatch_log`, and `NOT NULL` errors on `simulation_events`.
3. **Unify Rule Engine Contract (`P4-RE-01`, `P4-RE-02`, `P4-RE-03`)** — aligns FastAPI `/api/recommend`, Vite `/api/recommend`, `rule_engine.py`, `upload_batches.py`, and `tests/test_rule_engine.py`.
4. **Connect Remaining FastAPI & Frontend Endpoints (`P4-API-03`)** — wires `batch_service.py`, `dashboard_service.py` (`v_dashboard_summary`), and `receivers` to live Supabase.
5. **Complete DOSM Lookup, Ingestion & Phase 2 (`P4-RE-04`, `P4-ING-01`, `P4-RE-05`, `P4-DB-05`)** — closes the remaining deliverables in `PEMBAGIAN_TUGAS.md`.
