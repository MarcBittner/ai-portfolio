CREATE TABLE visit (
  id text PRIMARY KEY,
  kind text NOT NULL CHECK (kind IN ('service', 'sale')),
  store text NOT NULL,
  customer text NOT NULL,
  vehicle text NOT NULL,
  staff text NOT NULL,
  work text NOT NULL,
  closed_on date NOT NULL
);

CREATE TABLE review (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  source text NOT NULL,
  external_id text NOT NULL,
  author text NOT NULL,
  rating int NOT NULL CHECK (rating BETWEEN 1 AND 5),
  body text NOT NULL,
  posted_on date NOT NULL,
  store text NOT NULL,
  status text NOT NULL DEFAULT 'waiting' CHECK (status IN ('waiting', 'matched', 'review', 'unmatched')),
  visit_id text REFERENCES visit (id),
  decided_by text,
  UNIQUE (source, external_id)
);

CREATE TABLE candidate (
  review_id bigint NOT NULL REFERENCES review (id) ON DELETE CASCADE,
  visit_id text NOT NULL REFERENCES visit (id),
  score numeric(4, 2) NOT NULL,
  reasons text NOT NULL,
  PRIMARY KEY (review_id, visit_id)
);

-- Written in the same transaction as the review, so a saved review can never miss matching.
CREATE TABLE match_job (
  review_id bigint PRIMARY KEY REFERENCES review (id) ON DELETE CASCADE,
  attempts int NOT NULL DEFAULT 0,
  run_after timestamptz NOT NULL DEFAULT now(),
  state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued', 'dead')),
  last_error text
);

CREATE TABLE source_cursor (
  source text PRIMARY KEY,
  cursor text NOT NULL
);

CREATE TABLE sync_run (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  source text NOT NULL,
  started_at timestamptz NOT NULL DEFAULT now(),
  added int NOT NULL,
  updated int NOT NULL,
  unchanged int NOT NULL,
  set_aside int NOT NULL,
  retries int NOT NULL,
  error text
);

CREATE TABLE set_aside (
  source text NOT NULL,
  external_id text NOT NULL,
  reason text NOT NULL,
  payload text NOT NULL,
  PRIMARY KEY (source, external_id)
);
