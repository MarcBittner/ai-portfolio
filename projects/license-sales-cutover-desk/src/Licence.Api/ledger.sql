CREATE TABLE payment (
  processor_ref TEXT PRIMARY KEY,
  amount_cents  INTEGER NOT NULL
);
CREATE TABLE licence (
  number        INTEGER PRIMARY KEY AUTOINCREMENT,
  processor_ref TEXT NOT NULL
);
CREATE TABLE ledger (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  processor_ref TEXT NOT NULL,
  amount_cents  INTEGER NOT NULL
);

-- guard: one row per processor reference. A repeat changes 0 rows and nothing else runs.
INSERT INTO payment (processor_ref, amount_cents) VALUES ($ref, $cents)
ON CONFLICT (processor_ref) DO NOTHING;

-- then, in the same transaction:
INSERT INTO licence (processor_ref) VALUES ($ref);
INSERT INTO ledger (processor_ref, amount_cents) VALUES ($ref, $cents);
