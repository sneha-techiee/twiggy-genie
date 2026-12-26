-- Non-destructive compatibility migration for the supplied dataset and checkout flow.
-- Preserves all catalog rows and existing order confirmation records.
BEGIN;
ALTER TABLE dishes DROP CONSTRAINT IF EXISTS valid_spice_level;
ALTER TABLE dishes ADD CONSTRAINT valid_spice_level CHECK (spice_level BETWEEN 0 AND 5);
ALTER TABLE order_confirmations ADD COLUMN IF NOT EXISTS second_confirmed_at TIMESTAMPTZ;
COMMIT;
