create table if not exists spaces (
  id text primary key,
  clock timestamptz not null,
  live int not null,
  draft text not null,
  seen timestamptz not null default now()
);
create table if not exists versions (
  space text references spaces on delete cascade,
  version int,
  source text not null,
  primary key (space, version)
);
create table if not exists runs (
  space text,
  id int,
  version int not null,
  status text not null check (status in ('running', 'waiting', 'done', 'refused', 'stuck')),
  waiting text,
  until timestamptz,
  rev int not null default 0,
  source text not null,
  event json not null,
  input json not null,
  note text,
  primary key (space, id),
  foreign key (space, version) references versions on delete cascade
);
create table if not exists journal (
  space text,
  run int,
  seq int generated always as identity,
  step text not null,
  kind text not null check (kind in ('read', 'effect', 'model', 'approval', 'wait')),
  state text not null check (state in ('done', 'skipped')),
  input json,
  output json not null,
  tokens int not null default 0,
  by text not null default '',
  at timestamptz not null,
  replaced_in int,
  primary key (space, run, seq),
  foreign key (space, run) references runs on delete cascade
);
create unique index if not exists one_entry_per_step on journal (space, run, step) where replaced_in is null;
create table if not exists asks (
  space text,
  id int,
  run int not null,
  step text not null,
  version int not null,
  covers json not null,
  state text not null check (state in ('open', 'yes', 'no', 'replaced')),
  replaced_by int,
  primary key (space, id),
  foreign key (space, run) references runs on delete cascade
);
create unique index if not exists one_open_question_per_run on asks (space, run) where state = 'open';
create table if not exists plans (
  space text references spaces on delete cascade,
  version int,
  run int,
  rev int not null,
  outcome json not null,
  state text not null check (state in ('checked', 'started', 'moved', 'stayed', 'changed')),
  primary key (space, version, run)
);
create table if not exists jobs (
  space text references spaces on delete cascade,
  version int,
  state text not null check (state in ('running', 'stopped', 'done')),
  workers int not null default 0,
  primary key (space, version)
);
-- json, not jsonb, throughout: a card is shown in the order in which its author wrote it.
-- Stands in for the services outside. Like them, it has its own transaction and knows a call by its key.
create table if not exists outside (
  space text references spaces on delete cascade,
  key text,
  run int not null,
  tool text not null,
  input json not null,
  calls int not null default 1,
  at timestamptz not null,
  primary key (space, key)
);
