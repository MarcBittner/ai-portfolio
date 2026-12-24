-- V48__payments_drop_card_ref.sql
-- card_fingerprint replaced card_ref in V45. Backfill finished.
BEGIN;
DROP INDEX IF EXISTS payments_card_ref_idx;
ALTER TABLE payments DROP COLUMN card_ref;
COMMIT;
