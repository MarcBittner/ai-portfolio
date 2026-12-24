CREATE TABLE IF NOT EXISTS board (
  only_row boolean PRIMARY KEY DEFAULT true CHECK (only_row),
  as_of date NOT NULL,
  shipped int NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS wedding (
  id text PRIMARY KEY,
  couple text NOT NULL,
  date date NOT NULL,
  store text NOT NULL DEFAULT 'firebase' CHECK (store IN ('firebase', 'postgres'))
);
CREATE TABLE IF NOT EXISTS phone (
  wedding text NOT NULL REFERENCES wedding ON DELETE CASCADE,
  owner text NOT NULL,
  app text NOT NULL,
  last_seen date NOT NULL,
  unsent jsonb,
  website jsonb,
  PRIMARY KEY (wedding, owner)
);
CREATE TABLE IF NOT EXISTS firebase_party (
  wedding text NOT NULL REFERENCES wedding ON DELETE CASCADE,
  party text NOT NULL,
  update_time text NOT NULL,
  doc jsonb NOT NULL,
  PRIMARY KEY (wedding, party)
);
CREATE TABLE IF NOT EXISTS queue_event (
  seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  id text NOT NULL,
  wedding text NOT NULL REFERENCES wedding ON DELETE CASCADE,
  party text NOT NULL,
  op text NOT NULL CHECK (op IN ('set', 'delete')),
  update_time text NOT NULL,
  before jsonb,
  after jsonb
);
-- Postgres is the truth for a moved wedding. base_party is what both stores held when they last agreed.
CREATE TABLE IF NOT EXISTS moved_party (
  wedding text NOT NULL REFERENCES wedding ON DELETE CASCADE,
  party text NOT NULL,
  doc jsonb NOT NULL,
  PRIMARY KEY (wedding, party)
);
CREATE TABLE IF NOT EXISTS base_party (
  wedding text NOT NULL REFERENCES wedding ON DELETE CASCADE,
  party text NOT NULL,
  doc jsonb NOT NULL,
  PRIMARY KEY (wedding, party)
);
