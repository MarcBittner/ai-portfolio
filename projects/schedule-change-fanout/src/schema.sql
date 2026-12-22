CREATE TABLE teams (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE members (
  id INTEGER PRIMARY KEY, team_id INTEGER NOT NULL REFERENCES teams(id), name TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('coach','guardian')),
  channel TEXT NOT NULL CHECK (channel IN ('push','email','sms'))
);
CREATE INDEX members_team_channel ON members(team_id, channel);
CREATE TABLE games (
  id INTEGER PRIMARY KEY, home_id INTEGER NOT NULL REFERENCES teams(id), away_id INTEGER NOT NULL REFERENCES teams(id),
  field TEXT NOT NULL, kickoff TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'scheduled',
  version INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE events (
  seq INTEGER PRIMARY KEY, type TEXT NOT NULL, game_id INTEGER NOT NULL REFERENCES games(id),
  version INTEGER NOT NULL, field TEXT NOT NULL, kickoff TEXT NOT NULL
);
CREATE TABLE outbox (event_seq INTEGER PRIMARY KEY REFERENCES events(seq), published INTEGER NOT NULL DEFAULT 0);
CREATE TABLE deliveries (
  consumer TEXT NOT NULL, event_seq INTEGER NOT NULL REFERENCES events(seq),
  status TEXT NOT NULL DEFAULT 'pending', attempts INTEGER NOT NULL DEFAULT 0,
  due_tick INTEGER NOT NULL DEFAULT 0, note TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (consumer, event_seq)
);
CREATE INDEX deliveries_due ON deliveries(status, due_tick);
CREATE TABLE messages (
  id INTEGER PRIMARY KEY, event_seq INTEGER NOT NULL, member_id INTEGER NOT NULL REFERENCES members(id),
  body TEXT NOT NULL, UNIQUE (event_seq, member_id)
);
CREATE TABLE calendar (game_id INTEGER PRIMARY KEY, version INTEGER NOT NULL, field TEXT NOT NULL, kickoff TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE conflicts (field TEXT NOT NULL, kickoff TEXT NOT NULL, matches TEXT NOT NULL, PRIMARY KEY (field, kickoff));
