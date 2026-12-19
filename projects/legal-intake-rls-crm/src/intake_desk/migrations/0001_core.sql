-- Core schema: firms are tenants; every tenant-owned table carries firm_id.
create schema if not exists app;

create table firms (
  id uuid primary key,
  name text not null,
  slug text not null unique,
  state text not null,
  phone text not null,
  created_at timestamptz not null default now()
);

create table members (
  user_id uuid primary key,
  firm_id uuid not null references firms(id),
  name text not null,
  email text not null,
  role text not null check (role in ('admin', 'intake', 'viewer'))
);
create index members_firm_idx on members (firm_id);

create table leads (
  id uuid primary key,
  firm_id uuid not null references firms(id),
  name text not null,
  email text not null,
  phone text not null,
  source text not null,
  case_type text,
  stage text not null default 'new' check (stage in ('new', 'review', 'contacted', 'retained', 'declined')),
  message text not null,
  incident_date date,
  state text not null,
  opposing_party text,
  score int,
  sol_deadline date,
  conflict_status text not null default 'none' check (conflict_status in ('none', 'flagged', 'cleared')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  search tsvector generated always as (to_tsvector('english', name || ' ' || message)) stored
);
create index leads_firm_stage_created_idx on leads (firm_id, stage, created_at desc);
create index leads_search_idx on leads using gin (search);

-- Outreach touchpoints. Deliberately created without an index on lead_id: migration 0004 adds it live.
create table activities (
  id bigint generated always as identity primary key,
  firm_id uuid not null,
  lead_id uuid not null references leads(id),
  kind text not null,
  body text not null,
  created_at timestamptz not null default now()
);

create table playbook (
  id int generated always as identity primary key,
  firm_id uuid not null references firms(id),
  slug text not null,
  case_type text not null,
  title text not null,
  body text not null,
  tsv tsvector generated always as (to_tsvector('english', title || ' ' || body)) stored
);
create index playbook_tsv_idx on playbook using gin (tsv);
create index playbook_firm_idx on playbook (firm_id);

create table drafts (
  id bigint generated always as identity primary key,
  firm_id uuid not null,
  lead_id uuid not null references leads(id),
  body text not null,
  citations jsonb not null default '[]',
  author text not null check (author in ('template', 'model', 'person')),
  status text not null default 'pending' check (status in ('pending', 'approved', 'rejected', 'superseded')),
  note text,
  facts jsonb not null default '{}',
  created_at timestamptz not null default now(),
  decided_at timestamptz,
  decided_by uuid
);
create index drafts_lead_idx on drafts (lead_id, created_at desc);

create table outbox (
  id bigint generated always as identity primary key,
  firm_id uuid not null,
  lead_id uuid not null references leads(id),
  to_email text not null,
  subject text not null,
  body text not null,
  queued_at timestamptz not null default now()
);

create table conflicts_registry (
  id int generated always as identity primary key,
  firm_id uuid not null references firms(id),
  party text not null,
  matter text not null
);

create table audit_log (
  id bigint generated always as identity primary key,
  firm_id uuid not null,
  actor uuid,
  actor_name text not null,
  action text not null,
  entity text not null,
  entity_id text not null,
  detail jsonb not null default '{}',
  prev_hash text not null default '',
  hash text not null default '',
  at timestamptz not null default now()
);
create index audit_firm_idx on audit_log (firm_id, id);

-- Held-out labels for the offline eval. Never granted to the application role.
create table eval_gold (
  lead_id uuid primary key,
  case_type text not null,
  chunk_slug text not null
);

create table app.secret (k text primary key, v text not null);

create function app.touch() returns trigger language plpgsql as $$
begin new.updated_at := now(); return new; end $$;
create trigger leads_touch before update on leads for each row execute function app.touch();
