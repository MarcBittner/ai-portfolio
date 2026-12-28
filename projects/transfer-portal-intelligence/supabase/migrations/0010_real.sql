-- Real players: public facts only. Filled by data/load.sh from files that are not in the repository.
create extension if not exists pg_trgm;
create table r_teams (
  id text primary key, sport text not null, name text not null, nickname text, abbr text, conference text, level text, city text, state text, color text,
  coach text, coach_since int, coach_changed boolean, coach_note text, coach_src text, coach_as_of date, src text, as_of date
);
create index on r_teams (sport, conference);
create table r_players (
  id text primary key, sport text not null, name text not null, first text, last text, team_id text not null, pos text, pos_raw text, cls text, height int, weight int,
  home_city text, home_state text, high_school text, jersey text, seasons int, moves int, clock_left int, clock_note text,
  status text not null, status_date date, status_src text, dest_team_id text, dest_name text, gp int, gs int,
  stat_key text, stat_label text, stat_value numeric, stat_rank int, stat_of text, facts jsonb not null default '{}', sort_weight int not null default 0
);
create index on r_players (sport, status, pos);
create index on r_players (team_id);
create index on r_players (sport, sort_weight desc, id);
create index on r_players using gin (name gin_trgm_ops);
create table r_seasons (player_id text not null, season int not null, label text, team_id text, team_name text, level text, cls text, gp int, gs int, stats jsonb, src text, as_of date);
create index on r_seasons (player_id, season desc);
create table r_portal (id text primary key, sport text not null, cycle int not null, player_id text, name text, pos text, origin_team_id text, origin_name text, dest_team_id text, dest_name text, entered date, src text, as_of date);
create index on r_portal (sport, cycle, entered desc);
create index on r_portal (player_id);
create index on r_portal (origin_team_id, cycle);
create index on r_portal (dest_team_id, cycle);
create table r_needs (team_id text not null, sport text not null, pos text not null, rank int, band text, reasons jsonb, facts jsonb, next_window text);
create index on r_needs (sport, pos, rank);
create index on r_needs (team_id);
create table r_backtest (sport text, pos text, tested_on text, trained_on text, teams_named int, hits int, rule_named int, rule_hits int, base_rate numeric, note text, misses jsonb);
create table r_moveup (sport text, pos text, from_level text, to_level text, n int, outcomes jsonb, plain text, years text);
create table r_insights (sport text, key text, title text, data jsonb, src text, as_of date);

do $$
declare t text;
begin
  foreach t in array array['r_teams','r_players','r_seasons','r_portal','r_needs','r_backtest','r_moveup','r_insights'] loop
    execute format('alter table %I enable row level security', t);
    execute format('revoke all on %I from anon, authenticated', t);
    execute format('grant all on %I to service_role', t);
    execute format('grant select on %I to authenticated', t);
    execute format('create policy %I on %I for select to authenticated using (true)', t || '_read', t);
  end loop;
end $$;

create type r_card as (
  id text, sport text, name text, team_id text, team_name text, team_color text, conference text, level text, pos text, pos_raw text, cls text, height int, weight int,
  home_city text, home_state text, moves int, clock_left int, status text, status_date date, status_src text, dest_team_id text, dest_name text, gp int, gs int,
  stat_label text, stat_value numeric, stat_rank int, stat_of text, facts jsonb, total bigint
);

-- f keys: sport, pos[], cls[], status[], level[], conference, team, state[], height_min, height_max, weight_min, weight_max, clock_min, moves_min, moves_max, starts_min, days (entered within), q, sort
create function r_search(f jsonb, p_limit int default 25, p_offset int default 0) returns setof r_card
language sql stable security invoker set search_path = public as $$
  with m as materialized (
    select p.*, t.name as tname, t.color as tcolor, t.conference as tconf, t.level as tlevel
    from r_players p join r_teams t on t.id = p.team_id
    where p.sport = coalesce(f->>'sport', 'football')
      and (not f ? 'pos' or p.pos = any (array(select jsonb_array_elements_text(f->'pos'))))
      and (not f ? 'cls' or p.cls = any (array(select jsonb_array_elements_text(f->'cls'))))
      and (not f ? 'status' or p.status = any (array(select jsonb_array_elements_text(f->'status'))))
      and (not f ? 'level' or t.level = any (array(select jsonb_array_elements_text(f->'level'))))
      and (not f ? 'conference' or t.conference = f->>'conference')
      and (not f ? 'team' or p.team_id = f->>'team')
      and (not f ? 'state' or p.home_state = any (array(select jsonb_array_elements_text(f->'state'))))
      and (not f ? 'height_min' or p.height >= (f->>'height_min')::int)
      and (not f ? 'height_max' or p.height <= (f->>'height_max')::int)
      and (not f ? 'weight_min' or p.weight >= (f->>'weight_min')::int)
      and (not f ? 'weight_max' or p.weight <= (f->>'weight_max')::int)
      and (not f ? 'clock_min' or p.clock_left >= (f->>'clock_min')::int)
      and (not f ? 'moves_min' or p.moves >= (f->>'moves_min')::int)
      and (not f ? 'moves_max' or p.moves <= (f->>'moves_max')::int)
      and (not f ? 'starts_min' or p.gs >= (f->>'starts_min')::int)
      and (not f ? 'days' or p.status_date >= (select max(entered) from r_portal where sport = coalesce(f->>'sport', 'football')) - (f->>'days')::int)
      and (not f ? 'q' or p.name ilike '%' || replace(replace(replace(f->>'q', '%', ''), '_', ''), '\', '') || '%')
  )
  select id, sport, name, team_id, tname, tcolor, tconf, tlevel, pos, pos_raw, cls, height, weight, home_city, home_state, moves, clock_left,
    status, status_date, status_src, dest_team_id, dest_name, gp, gs, stat_label, stat_value, stat_rank, stat_of, facts, count(*) over ()
  from m
  order by
    case when f->>'sort' = 'newest' then status_date end desc nulls last,
    case when f->>'sort' = 'heaviest' then weight end desc nulls last,
    case when f->>'sort' = 'tallest' then height end desc nulls last,
    case when f->>'sort' = 'stat' then stat_value end desc nulls last,
    case when f->>'sort' = 'name' then name end,
    sort_weight desc, id
  limit least(p_limit, 200) offset p_offset
$$;

create function r_cards(p_ids text[]) returns setof r_card
language sql stable security invoker set search_path = public as $$
  select p.id, p.sport, p.name, p.team_id, t.name, t.color, t.conference, t.level, p.pos, p.pos_raw, p.cls, p.height, p.weight, p.home_city, p.home_state, p.moves, p.clock_left,
    p.status, p.status_date, p.status_src, p.dest_team_id, p.dest_name, p.gp, p.gs, p.stat_label, p.stat_value, p.stat_rank, p.stat_of, p.facts, count(*) over ()
  from r_players p join r_teams t on t.id = p.team_id where p.id = any (p_ids)
$$;
revoke all on function r_search(jsonb, int, int), r_cards(text[]) from public, anon;
grant execute on function r_search(jsonb, int, int), r_cards(text[]) to authenticated, service_role;
