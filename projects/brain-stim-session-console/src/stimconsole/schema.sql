create table if not exists workspace (
  id text primary key, online boolean not null default true, seen timestamptz not null default now());
create table if not exists patient (
  workspace text not null references workspace on delete cascade, code text not null,
  age int not null, motor_threshold int not null, planned int not null,
  primary key (workspace, code));
create table if not exists course_session (
  workspace text not null references workspace on delete cascade, record_id uuid not null,
  patient text not null, number int not null, pulses int not null, planned_pulses int not null,
  pauses int not null, max_offset_mm real not null, outcome text not null, phq9 int,
  received timestamptz not null default now(), primary key (workspace, record_id));
create table if not exists outbox (
  workspace text not null references workspace on delete cascade, record_id uuid not null,
  nonce bytea not null, ciphertext bytea not null, created timestamptz not null default now(),
  sent timestamptz, primary key (workspace, record_id));
create table if not exists audit (
  id bigserial primary key, workspace text not null references workspace on delete cascade,
  at timestamptz not null default now(), event text not null, detail text not null);
