create extension if not exists postgis schema public;
drop schema if exists "{schema}" cascade;
create schema "{schema}";
set search_path to "{schema}", public;

create table platform (now timestamptz not null);

create table station (
  id text primary key,
  name text not null,
  geog geography(point, 4326) not null
);

create table grid_cell (
  id int primary key,
  tile int not null,
  geog geography(point, 4326) not null
);
create index grid_cell_near on grid_cell using gist (geog);

-- One row per file in the lake. A run arrives in parts, and a corrected part is a new row, never an update.
create table part (
  id bigserial primary key,
  init_time timestamptz not null,
  lead_min int not null,
  lead_max int not null,
  revision int not null,
  published_at timestamptz,
  received_at timestamptz not null,
  path text not null,
  bytes bigint not null,
  row_count int not null,
  source_hash text not null unique,
  origin text not null,
  check (lead_min <= lead_max),
  check (published_at >= init_time),
  check (received_at >= coalesce(published_at, init_time)),
  unique (init_time, lead_min, lead_max, revision)
);
create index part_newest on part (init_time desc, received_at desc);

create table observation (
  station text not null references station,
  variable text not null,
  valid_time timestamptz not null,
  revision int not null,
  value double precision not null,
  received_at timestamptz not null,
  origin text not null,
  primary key (station, variable, valid_time, revision)
);

create table delivery (
  id text primary key,
  ord int not null,
  state text not null default 'waiting',
  message text not null default ''
);

-- Lake commits are written here in the same transaction as the catalog, then copied to _delta_log.
create table lake_commit (version int primary key, body text not null);

-- The two clocks. Without a source time the arrival here is the only thing that can be proved.
create function known_at(p part, clock text) returns timestamptz language sql stable as $$
  select case when clock = 'published' then coalesce(p.published_at, p.received_at) else p.received_at end
$$;

create function covers(p part, valid timestamptz) returns boolean language sql stable as $$
  select valid between p.init_time + make_interval(hours => p.lead_min)
                   and p.init_time + make_interval(hours => p.lead_max)
$$;

-- The rule: newest run known at the moment asked about, in the newest version known at that moment.
create function known_part(valid timestamptz, as_of timestamptz, clock text) returns setof part
language sql stable as $$
  select p.* from part p
  where p.init_time <= valid and p.init_time <= as_of and covers(p, valid) and known_at(p, clock) <= as_of
  order by p.init_time desc, known_at(p, clock) desc, p.revision desc
  limit 1
$$;

-- What a join on run time returns from today's archive: arrival is never looked at.
create function archive_part(valid timestamptz, newest_init timestamptz) returns setof part
language sql stable as $$
  select p.* from part p
  where p.init_time <= valid and p.init_time <= newest_init and covers(p, valid)
  order by p.init_time desc, p.revision desc
  limit 1
$$;

-- Latest version of each reading. Four or more equal readings in a row mean a stuck sensor.
create view current_observation as
with latest as (
  select distinct on (station, variable, valid_time) station, variable, valid_time, value, revision
  from observation order by station, variable, valid_time, revision desc
), numbered as (
  select *, row_number() over (partition by station, variable order by valid_time)
          - row_number() over (partition by station, variable, value order by valid_time) as island
  from latest
)
select station, variable, valid_time, value, revision,
       count(*) over (partition by station, variable, value, island) >= 4 as stuck
from numbered;

-- When each half of each run was due and when it came.
create view arrival as
select r.init_time, h.half, r.init_time + h.due as due_at, f.received_at, f.origin
from (select generate_series(min(init_time), (select now from platform) - interval '4 hours', interval '6 hours')
        as init_time from part) r
cross join (values ('0-18 h', 0, interval '2 h 30 min'), ('19-48 h', 19, interval '4 h')) h(half, first_lead, due)
left join lateral (
  select p.received_at, p.origin from part p
  where p.init_time = r.init_time and h.first_lead between p.lead_min and p.lead_max
  order by p.received_at limit 1
) f on true;
