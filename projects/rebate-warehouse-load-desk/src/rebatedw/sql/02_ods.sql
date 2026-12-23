-- Operational data store: one row per source record, newest change wins, repeats and older changes drop out.
CREATE OR REPLACE VIEW ods AS
SELECT batch, seq, system, entity, key, op, payload
FROM landing
QUALIFY row_number() OVER (PARTITION BY system, entity, key ORDER BY seq DESC, batch) = 1;
