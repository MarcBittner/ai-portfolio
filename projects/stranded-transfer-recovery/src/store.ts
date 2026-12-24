export const SCHEMA = `
CREATE TABLE IF NOT EXISTS transfers (
  num INTEGER PRIMARY KEY,
  id TEXT UNIQUE NOT NULL,
  idempotency_key TEXT UNIQUE NOT NULL,
  recipient TEXT NOT NULL,
  cents INTEGER NOT NULL CHECK (cents > 0),
  behaviour TEXT NOT NULL,
  partner TEXT NOT NULL DEFAULT 'A',
  status TEXT NOT NULL DEFAULT 'stopped'
);
CREATE TABLE IF NOT EXISTS history (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  transfer_id TEXT NOT NULL,
  type TEXT NOT NULL,
  step TEXT NOT NULL,
  detail TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_result_per_step ON history (transfer_id, step) WHERE type = 'completed';
CREATE TABLE IF NOT EXISTS postings (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  transfer_id TEXT NOT NULL,
  step TEXT NOT NULL,
  src TEXT NOT NULL,
  dst TEXT NOT NULL,
  cents INTEGER NOT NULL CHECK (cents > 0),
  UNIQUE (transfer_id, step)
);
CREATE TRIGGER IF NOT EXISTS postings_no_update BEFORE UPDATE ON postings
  BEGIN SELECT RAISE(ABORT, 'postings are append-only'); END;
CREATE TRIGGER IF NOT EXISTS postings_no_delete BEFORE DELETE ON postings
  BEGIN SELECT RAISE(ABORT, 'postings are append-only'); END;
CREATE TABLE IF NOT EXISTS partner_requests (
  key TEXT PRIMARY KEY,
  partner TEXT NOT NULL,
  transfer_id TEXT NOT NULL,
  status TEXT,
  attempts INTEGER NOT NULL
);
`;

export const DROP = `
DROP TABLE IF EXISTS transfers;
DROP TABLE IF EXISTS history;
DROP TABLE IF EXISTS postings;
DROP TABLE IF EXISTS partner_requests;
`;
