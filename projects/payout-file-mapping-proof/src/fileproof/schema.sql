CREATE TABLE ledger (
  id        TEXT PRIMARY KEY,
  reference TEXT NOT NULL,
  day       TEXT NOT NULL,
  currency  TEXT NOT NULL,
  net_minor INTEGER NOT NULL,
  merchant  TEXT NOT NULL,
  source    TEXT NOT NULL
) STRICT;

CREATE TABLE staging (
  line      INTEGER PRIMARY KEY,
  id        TEXT NOT NULL,
  reference TEXT NOT NULL,
  day       TEXT NOT NULL,
  currency  TEXT NOT NULL,
  net_minor INTEGER NOT NULL,
  merchant  TEXT NOT NULL,
  left_out  TEXT NOT NULL
) STRICT;

CREATE TABLE advice (
  day         TEXT NOT NULL,
  currency    TEXT NOT NULL,
  total_minor INTEGER NOT NULL,
  PRIMARY KEY (day, currency)
) STRICT;

CREATE VIEW proof AS
WITH file AS (
  SELECT s.day, s.currency, SUM(s.net_minor) AS file_minor,
         SUM(NOT EXISTS (SELECT 1 FROM ledger l WHERE l.id = s.id)) AS new_rows
  FROM staging s WHERE s.left_out = '' GROUP BY s.day, s.currency
), keys AS (
  SELECT day, currency FROM file UNION SELECT day, currency FROM advice
)
SELECT k.day, k.currency, COALESCE(f.file_minor, 0) AS file_minor, a.total_minor
FROM keys k
LEFT JOIN file f USING (day, currency)
LEFT JOIN advice a USING (day, currency)
WHERE a.total_minor IS NOT NULL OR f.new_rows > 0;

CREATE VIEW conflicts AS
SELECT s.line, s.id, s.currency, s.net_minor, l.net_minor AS loaded_minor, l.currency AS loaded_currency, l.day AS loaded_day, l.source
FROM staging s JOIN ledger l USING (id)
WHERE s.left_out = '' AND (s.net_minor <> l.net_minor OR s.currency <> l.currency OR s.day <> l.day);
