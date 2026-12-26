-- Require an explicit user approval separate from the preview tool call.
BEGIN;
ALTER TABLE order_confirmations ADD COLUMN IF NOT EXISTS confirmed_at TIMESTAMPTZ;
COMMIT;
