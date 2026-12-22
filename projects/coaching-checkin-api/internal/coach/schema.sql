DROP TABLE IF EXISTS messages, idempotency, readings, checkins, members, coaches;

CREATE TABLE coaches (id int PRIMARY KEY, name text NOT NULL);

CREATE TABLE members (
  id       int PRIMARY KEY,
  name     text NOT NULL,
  goal     text NOT NULL,
  coach_id int NOT NULL REFERENCES coaches
);

CREATE TABLE checkins (
  member_id   int NOT NULL REFERENCES members,
  day         date NOT NULL,
  sleep_hours float8 NOT NULL CHECK (sleep_hours BETWEEN 0 AND 24),
  steps       int NOT NULL CHECK (steps BETWEEN 0 AND 100000),
  mood        int NOT NULL CHECK (mood BETWEEN 1 AND 5),
  note        text NOT NULL DEFAULT '',
  PRIMARY KEY (member_id, day)
);

CREATE TABLE readings (
  member_id int NOT NULL REFERENCES members,
  kind      text NOT NULL,
  taken_at  timestamptz NOT NULL,
  value     float8 NOT NULL,
  PRIMARY KEY (member_id, kind, taken_at)
);

CREATE INDEX readings_kind_time ON readings (kind, taken_at) INCLUDE (member_id, value);

CREATE TABLE messages (
  id        bigserial PRIMARY KEY,
  member_id int NOT NULL REFERENCES members,
  body      text NOT NULL,
  sent_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX messages_member_sent ON messages (member_id, sent_at DESC);

CREATE TABLE idempotency (
  key       text PRIMARY KEY,
  member_id int NOT NULL,
  body_hash text NOT NULL
);
