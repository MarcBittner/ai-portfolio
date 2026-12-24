-- One night. The clock is compressed: "rate" clock seconds pass in one real second.
create table public.night (
  id int primary key check (id = 1),
  run uuid not null default gen_random_uuid(),
  clock_start timestamptz not null,
  rate int not null check (rate > 0),
  started_at timestamptz,
  finished_at timestamptz,
  -- a random word from the browser of the visitor who pressed the button
  started_by text,
  writer_down boolean not null default false,
  -- refusals in a row, and the clock time before which the writer is not asked again
  refusals int not null default 0,
  ask_again_at timestamptz
);

create function public.night_clock() returns timestamptz language sql volatile set search_path = '' as $$
  select n.clock_start + coalesce(least(clock_timestamp(), n.finished_at) - n.started_at, interval '0') * n.rate
  from public.night n where n.id = 1
$$;

create table public.core (
  id text primary key,
  body text,
  text_hash text,
  status text not null default 'writing' check (status in ('writing', 'proving', 'repairing', 'proved', 'needs_person', 'gave_up'))
);

create table public.step (
  id bigint generated always as identity primary key,
  -- lesson or core + step + hash of the input: the same work never gets a second row
  key text not null unique,
  subject text not null,
  name text not null,
  input jsonb not null,
  asks_writer boolean not null,
  due_at timestamptz not null,
  -- clock time before which the step must not start
  not_before timestamptz,
  status text not null default 'ready' check (status in ('ready', 'running', 'done', 'skipped')),
  lease_token uuid,
  -- real time, not clock time
  lease_until timestamptz,
  created_at timestamptz not null default now()
);
create index step_next on public.step (due_at, id) where status in ('ready', 'running');

-- The ledger. One row for every time a step was started, written before the work begins.
create table public.ledger (
  id bigint generated always as identity primary key,
  step_id bigint not null references public.step on delete cascade,
  step_key text not null,
  subject text not null,
  name text not null,
  asks_writer boolean not null,
  worker_pid int not null,
  started_at timestamptz not null default clock_timestamp(),
  clock_at timestamptz not null default public.night_clock(),
  ended_at timestamptz,
  -- refused: the writer said no. failed: its answer could not be used. lost: the worker died or lost its lease before the result was stored
  outcome text check (outcome in ('done', 'refused', 'failed', 'lost')),
  tokens_in int not null default 0,
  tokens_out int not null default 0
);
create index ledger_step on public.ledger (step_id);

create table public.worker (
  id bigint generated always as identity primary key,
  pid int not null,
  started_at timestamptz not null default clock_timestamp(),
  clock_at timestamptz,
  ended_at timestamptz,
  ended_how text
);

-- Every text a lesson or core has had, in order, with what was wrong in it.
create table public.version (
  id bigint generated always as identity primary key,
  subject text not null,
  try int not null,
  body text not null,
  text_hash text not null,
  made_by text not null check (made_by in ('writer', 'theme', 'repair', 'reserve')),
  changed jsonb not null default '[]',
  proof_id bigint references public.proof,
  -- the first line that was not right
  problem jsonb
);
create index version_subject on public.version (subject, id);

alter table public.night enable row level security;
alter table public.core enable row level security;
alter table public.step enable row level security;
alter table public.ledger enable row level security;
alter table public.worker enable row level security;
alter table public.version enable row level security;
revoke all on public.night, public.core, public.step, public.ledger, public.worker, public.version from anon, authenticated;
