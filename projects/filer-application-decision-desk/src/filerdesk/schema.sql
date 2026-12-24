create table rooms (id text primary key, last_seen real not null);
create table applications (
  id integer primary key,
  room text not null references rooms on delete cascade,
  number text not null,
  status text not null,
  run integer,
  unique (room, number)
);
create table submissions (
  room text not null references rooms on delete cascade,
  key text not null,
  body text not null,
  application integer not null,
  primary key (room, key)
);
-- Stands in for a versioned bucket: a key can be written again, an old version stays.
create table objects (
  room text not null references rooms on delete cascade,
  key text not null,
  version integer not null,
  body text not null,
  primary key (room, key, version)
);
create table runs (
  id integer primary key,
  application integer not null references applications on delete cascade,
  version integer not null,
  form text not null,
  sha256 text not null,
  submitted_on text not null,
  evidence text not null,
  state text not null,
  step text not null,
  data text not null default '{}',
  token text unique,
  fault text
);
create table attempts (
  id integer primary key,
  run integer not null references runs on delete cascade,
  step text not null,
  attempt integer not null,
  error text,
  detail text not null,
  wait real,
  at text not null
);
create table decisions (
  id integer primary key,
  run integer not null references runs on delete cascade,
  examiner text not null,
  outcome text not null,
  note text not null,
  at text not null,
  unique (run, examiner)
);
-- One number for one approved application, whatever the number of tries.
create table access_numbers (
  application integer primary key references applications on delete cascade,
  run integer not null,
  number text not null unique,
  tax_number text not null
);
create table letters (
  run integer primary key references runs on delete cascade,
  body text not null
);
create table audit (
  room text not null references rooms on delete cascade,
  seq integer not null,
  at text not null,
  actor text not null,
  action text not null,
  application text not null,
  detail text not null,
  prev text not null,
  hash text not null,
  primary key (room, seq)
);
create trigger audit_no_update before update on audit
begin select raise(abort, 'the audit trail is append-only'); end;
create trigger audit_no_delete before delete on audit when exists (select 1 from rooms where id = old.room)
begin select raise(abort, 'the audit trail is append-only'); end;
