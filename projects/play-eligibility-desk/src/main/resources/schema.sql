create table if not exists account (
  id text primary key,
  label text not null,
  home_state text not null,
  age int not null,
  kyc text not null,
  mfa boolean not null,
  known_device boolean not null,
  self_excluded boolean not null,
  weekly_loss_limit numeric(12,2) not null,
  week_loss numeric(12,2) not null,
  open_stake numeric(12,2) not null default 0
);
create table if not exists decision (
  seq bigserial primary key,
  idem_key text not null unique,
  fingerprint text not null,
  account_id text not null,
  state text not null,
  stake numeric(12,2) not null,
  verdict text not null,
  body text not null,
  decided_at timestamptz not null default now()
);
create table if not exists outbox (
  seq bigserial primary key,
  topic text not null,
  account_id text not null,
  payload text not null,
  created_at timestamptz not null default now()
);
