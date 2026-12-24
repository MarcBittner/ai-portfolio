-- Keep the highest source version. A deleted record is removed from the table.
MERGE INTO events USING (
  SELECT * FROM incoming
  QUALIFY row_number() OVER (PARTITION BY feed, record_id ORDER BY version DESC) = 1
) AS new
ON events.feed = new.feed AND events.record_id = new.record_id
WHEN MATCHED AND new.version > events.version AND new.is_deleted THEN DELETE
WHEN MATCHED AND new.version > events.version THEN UPDATE SET
  version = new.version, batch_id = new.batch_id, kind = new.kind, happened_at = new.happened_at,
  label = new.label, amount = new.amount, limit_max = new.limit_max, unit = new.unit,
  src_file = new.src_file, src_row = new.src_row
WHEN NOT MATCHED AND NOT new.is_deleted THEN INSERT BY NAME;
