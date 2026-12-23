-- The fault on purpose: every delivered change is kept as if it were a new record.
CREATE OR REPLACE VIEW ods AS
SELECT batch, seq, system, entity, key, 'I' AS op, payload FROM landing;
