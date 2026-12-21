create table records (
  dataset text not null check (dataset in ('sports', 'customer')),
  ord int not null, id text not null, source text not null, raw jsonb not null,
  primary key (dataset, id)
);
create index on records (dataset, ord);
create table truth_key (
  dataset text not null, id text not null, entity text not null, trap text not null default '',
  primary key (dataset, id)
);

create table visitors (
  id uuid primary key references auth.users (id) on delete cascade,
  created_at bigint not null,
  seen_at bigint not null
);
create index on visitors (seen_at);
create table decisions (
  visitor uuid not null default auth.uid() references visitors (id) on delete cascade,
  dataset text not null check (dataset in ('sports', 'customer')), a text not null, b text not null,
  verdict text not null check (verdict in ('merge', 'no_merge')),
  primary key (visitor, dataset, a, b)
);
create table proposals (
  visitor uuid not null default auth.uid() references visitors (id) on delete cascade,
  dataset text not null check (dataset in ('sports', 'customer')), a text not null, b text not null,
  proposal jsonb not null,
  primary key (visitor, dataset, a, b)
);
create table audit (
  id bigserial primary key,
  visitor uuid not null default auth.uid() references visitors (id) on delete cascade,
  dataset text not null check (dataset in ('sports', 'customer')), entry jsonb not null
);
create index on audit (visitor, dataset, id);
