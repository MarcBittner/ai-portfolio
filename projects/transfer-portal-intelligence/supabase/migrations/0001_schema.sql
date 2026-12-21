create table conferences (id text primary key, name text not null);
create table schools (id text primary key, name text not null, conf_id text not null, aliases jsonb not null);
create table athletes (
  id text primary key, first text, last text, sport text, position text, cls text, redshirt boolean, elig_left int, height int, weight int,
  home_town text, home_state text, school_id text, juco_school text, stat_label text, stat_value int, prod text, agent_base text, hs_school text, decoy text
);
create index on athletes (sport, position);
create table events (id serial primary key, athlete_id text not null, day int not null, type text not null, agent text, detail text);
create index on events (athlete_id, day);
create table source_records (id text primary key, feed text not null, day int not null, run_day int not null, athlete_id text, accepted boolean not null, reject_reason text, fields jsonb not null);
create index on source_records (feed, run_day);
create index on source_records (athlete_id);
create table links (record_id text primary key, athlete_id text not null, method text not null, score real);
create table review_items (record_id text primary key, candidates jsonb not null);
create table truth_key (record_id text primary key, athlete_id text, trap text);
create table stats (athlete_id text not null, season int not null, source text, games int, stat_label text, stat_value int);
create index on stats (athlete_id);
create table provider_records (first text, last text, sport text, position text, height int, agent text, home_state text);

create table visitors (
  id uuid primary key references auth.users (id) on delete cascade,
  day int not null default 1,
  created_at bigint not null,
  seen_at bigint not null
);
create index on visitors (seen_at);
create table decisions (
  visitor uuid not null default auth.uid() references visitors (id) on delete cascade,
  record_id text not null, verdict text not null, athlete_id text,
  primary key (visitor, record_id)
);
create table lists (
  id serial primary key,
  visitor uuid not null default auth.uid() references visitors (id) on delete cascade,
  name text not null, filters jsonb not null, seen_ids jsonb not null, seen_day int not null
);
create index on lists (visitor);
create table notes (
  visitor uuid not null default auth.uid() references visitors (id) on delete cascade,
  athlete_id text not null, status text, note text,
  primary key (visitor, athlete_id)
);
create table follows (
  visitor uuid not null default auth.uid() references visitors (id) on delete cascade,
  kind text not null, ref text not null,
  primary key (visitor, kind, ref)
);
