CREATE TABLE IF NOT EXISTS accounts (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, contact TEXT NOT NULL, lang TEXT NOT NULL CHECK (lang IN ('en', 'de')),
  seats INTEGER NOT NULL, active_seats INTEGER NOT NULL, unit_cents INTEGER NOT NULL, floor_cents INTEGER NOT NULL,
  renews_on TEXT NOT NULL, budget_cents INTEGER NOT NULL, status TEXT NOT NULL
    CHECK (status IN ('waiting', 'drafted', 'person', 'agreed', 'billing_unknown', 'renewed')),
  person_reason TEXT, person_price INTEGER NOT NULL DEFAULT 0, reading TEXT);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INTEGER NOT NULL, sender TEXT NOT NULL, body TEXT NOT NULL,
  sent_on TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS offers (
  id INTEGER PRIMARY KEY AUTOINCREMENT, account_id INTEGER NOT NULL, state TEXT NOT NULL
    CHECK (state IN ('draft', 'sent', 'dropped')),
  terms TEXT NOT NULL, text TEXT NOT NULL, source TEXT NOT NULL, note TEXT NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS one_open_draft ON offers (account_id) WHERE state = 'draft';
CREATE TABLE IF NOT EXISTS billing_orders (
  order_key TEXT PRIMARY KEY, account_id INTEGER NOT NULL, seats INTEGER NOT NULL, years INTEGER NOT NULL,
  total_cents INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS billing_faults (account_id INTEGER PRIMARY KEY, fault TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS seeded (day TEXT NOT NULL)
