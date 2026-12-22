create schema if not exists auth;
create or replace function auth.uid() returns uuid language sql stable as
$$ select nullif(current_setting('request.jwt.claims', true)::json ->> 'sub', '')::uuid $$;

create schema app;

create table app.brands (
  id uuid primary key default gen_random_uuid(),
  name text not null unique check (length(name) between 2 and 60),
  created_at timestamptz not null default now()
);
create table app.users (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  kind text not null check (kind in ('brand', 'counsel', 'candidate')),
  state text
);
create table app.memberships (
  user_id uuid not null references app.users on delete cascade,
  brand_id uuid not null references app.brands on delete cascade,
  role text not null check (role in ('owner', 'counsel')),
  primary key (user_id, brand_id)
);
create table app.documents (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references app.brands on delete cascade,
  title text not null,
  status text not null default 'draft' check (status in ('draft', 'published')),
  published_at timestamptz
);
create table app.items (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references app.documents on delete cascade,
  number int not null check (number between 1 and 23),
  title text not null,
  body text not null default '',
  status text not null default 'drafted' check (status in ('drafted', 'in_review', 'changes_requested', 'approved')),
  unique (document_id, number)
);
create table app.notes (
  id uuid primary key default gen_random_uuid(),
  item_id uuid not null references app.items on delete cascade,
  author_id uuid not null references app.users,
  audience text not null check (audience in ('counsel_only', 'brand_and_counsel')),
  body text not null check (length(body) between 1 and 2000),
  created_at timestamptz not null default now()
);
create table app.addenda (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references app.documents on delete cascade,
  state text not null,
  body text not null,
  unique (document_id, state)
);
create table app.deliveries (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references app.documents on delete cascade,
  candidate_id uuid not null references app.users,
  delivered_at timestamptz not null default now(),
  received_at timestamptz,
  unique (document_id, candidate_id)
);
create table app.events (
  id bigint generated always as identity primary key,
  brand_id uuid not null references app.brands on delete cascade,
  actor_id uuid references app.users,
  name text not null,
  detail text not null default '',
  at timestamptz not null default now()
);
