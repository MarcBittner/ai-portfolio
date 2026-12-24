create table if not exists people (person text primary key);
create table if not exists raw_payloads (
  person text not null references people on delete cascade,
  side text not null check (side in ('current', 'new')),
  body text not null,
  sha256 text not null,
  primary key (person, side)
);
create table if not exists runs (
  id uuid primary key,
  options json not null,
  shared boolean not null default false,
  state text not null default 'open' check (state in ('open', 'done', 'failed')),
  report json,
  created_at timestamptz not null default now()
);
create table if not exists work_items (
  run_id uuid not null references runs on delete cascade,
  person text not null references people on delete cascade,
  done boolean not null default false,
  leased_by text,
  leased_until timestamptz,
  attempts integer not null default 0,
  primary key (run_id, person)
);
create index if not exists open_items on work_items (run_id, person) where not done;
create table if not exists results (
  run_id uuid not null references runs on delete cascade,
  person text not null references people on delete cascade,
  result json not null,
  result_hash text not null,
  raw_current_hash text not null,
  raw_new_hash text not null,
  rules_hash text not null,
  definition_hash text not null,
  fixed_by_rules boolean,
  milliseconds real not null,
  calculated_by text not null,
  primary key (run_id, person)
);
