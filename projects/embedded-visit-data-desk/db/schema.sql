create table if not exists workspace (
  id uuid primary key,
  secret text not null,
  born timestamptz not null default now(),
  touched timestamptz not null default now()
);

create table if not exists client_app (
  ws uuid not null references workspace on delete cascade,
  app text not null,
  message text not null,
  read_by text not null,
  read_note text not null default '',
  receiver text not null default 'number' check (receiver in ('number', 'repeat')),
  next_request text not null default 'ok' check (next_request in ('ok', 'lost', 'late', 'down')),
  asks jsonb not null,
  primary key (ws, app)
);

create table if not exists patient (
  ws uuid not null,
  app text not null,
  id text not null,
  pos int not null,
  record jsonb not null,
  checked jsonb,
  checked_at timestamptz,
  primary key (ws, app, id),
  foreign key (ws, app) references client_app on delete cascade
);

create table if not exists attempt (
  seq bigint generated always as identity primary key,
  ws uuid not null,
  app text not null,
  patient text not null,
  message_id uuid not null,
  number int not null,
  data jsonb not null,
  outcome text not null default 'started' check (outcome in ('started', 'unknown', 'delivered', 'refused')),
  started_at timestamptz not null default now(),
  ms int,
  foreign key (ws, app, patient) references patient on delete cascade
);
create index if not exists attempt_patient on attempt (ws, app, patient, seq);
create unique index if not exists one_send_at_a_time on attempt (ws, app, patient) where outcome = 'started';

-- The client's side. Only the client's receiver writes here.
create table if not exists client_held (
  ws uuid not null references workspace on delete cascade,
  app text not null,
  app_user text not null,
  number int not null,
  message_id uuid not null,
  seen uuid[] not null,
  data jsonb not null,
  primary key (ws, app, app_user)
);
create table if not exists client_log (
  seq bigint generated always as identity primary key,
  ws uuid not null references workspace on delete cascade,
  app text not null,
  app_user text not null,
  number int not null,
  result text not null,
  at timestamptz not null default now()
);
create table if not exists client_waiting (
  seq bigint generated always as identity primary key,
  ws uuid not null references workspace on delete cascade,
  app text not null,
  app_user text not null,
  body jsonb not null
);
