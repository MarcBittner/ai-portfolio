CREATE TABLE events (
  feed VARCHAR, record_id VARCHAR, version BIGINT, is_deleted BOOLEAN,
  batch_id VARCHAR, kind VARCHAR, happened_at TIMESTAMP, label VARCHAR,
  amount DOUBLE, limit_max DOUBLE, unit VARCHAR,
  src_file VARCHAR, src_row INTEGER
);
CREATE TABLE incoming AS FROM events;
CREATE TABLE staged AS SELECT 0 AS file_no, * FROM events;
CREATE TABLE baseline AS FROM events;
