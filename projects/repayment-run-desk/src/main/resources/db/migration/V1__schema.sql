create table advance (
  member_id text primary key,
  amount_cents bigint not null check (amount_cents > 0),
  due_date date not null,
  pay_every_days int not null,
  prior_returns int not null default 0,
  status text not null default 'DUE'
);

create table debit (
  id bigserial primary key,
  member_id text not null references advance,
  idempotency_key text not null unique,
  status text not null,
  created_at timestamptz not null default now()
);

create unique index one_open_debit_per_member on debit (member_id) where status in ('SENT', 'UNKNOWN', 'PAID');

create table event (
  id bigserial primary key,
  member_id text not null references advance,
  happened_on date not null,
  detail text not null
);

create table ledger_entry (
  id bigserial primary key,
  member_id text not null,
  posted_at timestamptz not null,
  amount_cents bigint not null,
  kind text not null
);
