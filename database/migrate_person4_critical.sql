-- =============================================================================
-- Person 4 Critical Schema Migration (Run Once in Supabase SQL Editor)
-- =============================================================================
-- Safe idempotent migration for an already-created Supabase database:
--   1. Fixes batches.discount_percent overflow (NUMERIC(5,4) -> NUMERIC(5,2))
--   2. Adds DEFAULT NOW() to simulation_events.timestamp
--   3. Adds cold_storage + contact columns to receivers
--   4. Removes legacy RCV-* seed rows (if no dispatch_log FK references them)
-- After running this file, run database/seed_receivers.sql.
-- =============================================================================

ALTER TABLE public.batches
    ALTER COLUMN discount_percent TYPE NUMERIC(5, 2);

ALTER TABLE public.batches
    ALTER COLUMN discount_percent SET DEFAULT 0.00;

ALTER TABLE public.simulation_events
    ALTER COLUMN timestamp SET DEFAULT NOW();

ALTER TABLE public.receivers
    ADD COLUMN IF NOT EXISTS cold_storage BOOLEAN DEFAULT FALSE;

ALTER TABLE public.receivers
    ADD COLUMN IF NOT EXISTS contact VARCHAR(64);

DELETE FROM public.receivers r
WHERE r.receiver_id LIKE 'RCV-%'
  AND NOT EXISTS (
      SELECT 1 FROM public.dispatch_log d WHERE d.receiver_id = r.receiver_id
  );
