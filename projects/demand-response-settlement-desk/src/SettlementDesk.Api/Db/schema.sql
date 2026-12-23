drop table if exists settlement_lines, settlement_runs, statements, events, meter_intervals,
  declaration_lines, declarations, outages, enrollments, sites, customers, programs cascade;

-- Market rules are rows, so a rule change is a data change.
create table programs (
  code text primary key, name text not null,
  min_kw int not null, max_notice_min int not null, max_meter_interval_min int not null,
  baseline_days int not null, baseline_use int not null check (baseline_use <= baseline_days),
  energy_price numeric(10,2) not null, capacity_price numeric(10,2) not null, penalty_rate numeric(10,2) not null);

create table customers (id int primary key, name text not null, share_pct numeric(5,2) not null check (share_pct between 0 and 100));

create table sites (
  id int primary key, customer_id int not null references customers, name text not null,
  resource text not null check (resource in ('curtailment','battery','generator')),
  zone text not null, meter_id text not null unique, utility_account text,
  nameplate_kw int not null, tested_kw int not null, notice_min int not null, meter_interval_min int not null,
  emergency_permit boolean not null default false);

create table enrollments (
  site_id int not null references sites, program_code text not null references programs,
  status text not null check (status in ('pending','accepted')),
  committed_kw int not null check (committed_kw > 0),
  request_key text not null unique, market_reference text,
  effective_from date not null,
  primary key (site_id, program_code));

create table outages (
  id serial primary key, site_id int not null references sites,
  day date not null, kw int not null check (kw > 0), reason text not null);

create table declarations (
  id serial primary key, program_code text not null references programs, day date not null,
  sent_at timestamptz not null default now(), market_reference text not null);
create table declaration_lines (declaration_id int not null references declarations on delete cascade, site_id int not null references sites, kw int not null, primary key (declaration_id, site_id));

create table meter_intervals (site_id int not null references sites, starts_at timestamp not null, kw numeric(10,1) not null, primary key (site_id, starts_at));

create table events (id int primary key, program_code text not null references programs, day date not null, start_hour int not null, end_hour int not null check (end_hour > start_hour));

create table statements (event_id int not null references events, site_id int not null references sites, mwh numeric(10,3) not null, amount numeric(12,2) not null, primary key (event_id, site_id));

-- Runs are appended, never edited: each keeps the inputs it used.
create table settlement_runs (id serial primary key, event_id int not null references events, ran_at timestamptz not null default now(), input_hash text not null);
create table settlement_lines (run_id int not null references settlement_runs on delete cascade, site_id int not null references sites, status text not null, detail jsonb not null, primary key (run_id, site_id));
create index meter_by_day on meter_intervals (site_id, (starts_at::date));
