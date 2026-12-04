# Debug Log — FreshGuard (`final-ait201`)

> Chronological troubleshooting record of root causes, database migrations, and cross-module fixes.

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

### 6. Remaining Open Items (Tracked in `docs/PERSON_4_FIXING.md`)
- **High:** `P4-API-03` (wire FastAPI `batch_service.py` & `dashboard_service.py` + `receivers` to Supabase), `P4-RE-02` (Python/JS `dte < 0` & preview parity), `P4-RE-03` (`upload_batches.py` join on `lot_id == batch_id` instead of positional index).
- **Medium / Phase 2:** `P4-DB-03`, `P4-DB-05`, `P4-RE-04` (DOSM `item.parquet` market price lookup), `P4-ING-01`, `P4-RE-05` (ReFED 10-destination upgrade).
