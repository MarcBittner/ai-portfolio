create type tpi_p as (
  id text, first text, last text, sport text, "position" text, cls text, redshirt boolean, elig_left int, height int, weight int,
  home_town text, home_state text, school_id text, juco_school text, stat_label text, stat_value int, prod text, agent_base text, hs_school text, decoy text,
  last_type text, entry_day int, commit_day int, dest text, link_method text, commit_record text, status text, cur_school_id text, agent text,
  conf_id text, cur_name text, origin_name text, origin_conf text
);

create function tpi_links_eff() returns table (record_id text, athlete_id text, method text)
language sql stable security invoker set search_path = public as $$
  select l.record_id, l.athlete_id, 'rule'::text from links l
  union all
  select d.record_id, d.athlete_id, 'approved'::text from decisions d where d.visitor = auth.uid() and d.verdict = 'merge' and d.athlete_id is not null
$$;

create function tpi_cur(p_day int) returns setof tpi_p
language sql stable security invoker set search_path = public as $$
  with commits as (
    select distinct on (l.athlete_id) l.athlete_id, l.method, r.id as record_id, r.day as commit_day, r.fields->>'school_id' as dest
    from tpi_links_eff() l join source_records r on r.id = l.record_id where r.day <= p_day order by l.athlete_id, r.day
  ),
  lastev as (
    select distinct on (athlete_id) athlete_id, type, day as ev_day from events where type in ('entered','withdrew') and day <= p_day order by athlete_id, day desc, id desc
  ),
  agents as (
    select distinct on (athlete_id) athlete_id, agent from events where type = 'agent_change' and day <= p_day order by athlete_id, day desc, id desc
  ),
  c0 as (
    select a.*, le.type as last_type, case when le.type = 'entered' then le.ev_day end as entry_day, c.commit_day, c.dest, c.method as link_method, c.record_id as commit_record,
      case when c.dest is not null and le.type = 'entered' then 'committed' when le.type = 'entered' then 'portal' else 'rostered' end as status,
      case when c.dest is not null and le.type = 'entered' then c.dest when le.type = 'entered' then null else a.school_id end as cur_school_id,
      case when ag.athlete_id is not null then ag.agent else a.agent_base end as agent
    from athletes a
    left join lastev le on le.athlete_id = a.id
    left join commits c on c.athlete_id = a.id and le.type = 'entered'
    left join agents ag on ag.athlete_id = a.id
    where a.school_id is not null or le.type is not null
  )
  select c0.*, s.conf_id, s.name, os.name, os.conf_id
  from c0 left join schools s on s.id = c0.cur_school_id left join schools os on os.id = c0.school_id
$$;

create function tpi_filtered(p_day int, f jsonb) returns setof tpi_p
language sql stable security invoker set search_path = public as $$
  select p.* from tpi_cur(p_day) p where
    (not f ? 'sport' or p.sport = f->>'sport')
    and (not f ? 'position' or p."position" = any (array(select jsonb_array_elements_text(f->'position'))))
    and (not f ? 'cls' or p.cls = any (array(select jsonb_array_elements_text(f->'cls'))))
    and (not f ? 'elig_min' or p.elig_left >= (f->>'elig_min')::int)
    and (not f ? 'conf' or p.conf_id = f->>'conf')
    and (not f ? 'state' or p.home_state = any (array(select jsonb_array_elements_text(f->'state'))))
    and (not f ? 'status' or p.status = any (array(select jsonb_array_elements_text(f->'status'))))
    and (not f ? 'height_min' or p.height >= (f->>'height_min')::int)
    and (not f ? 'height_max' or p.height <= (f->>'height_max')::int)
    and (not f ? 'stat_min' or p.stat_value >= (f->>'stat_min')::int)
    and (f->>'agent' is distinct from 'yes' or p.agent is not null)
    and (f->>'agent' is distinct from 'no' or p.agent is null)
    and (not f ? 'q' or (p.first || ' ' || p.last) ilike '%' || replace(replace(replace(f->>'q', '%', ''), '_', ''), '\', '') || '%')
    and (not f ? 'school' or p.cur_school_id = f->>'school' or p.school_id = f->>'school')
    and (not f ? 'prod' or p.prod = any (array(select jsonb_array_elements_text(f->'prod'))))
$$;

create function tpi_search(p_day int, f jsonb, p_page int, p_size int) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select p.*, count(*) over ()::int as total from tpi_filtered(p_day, f) p
    order by (p.status = 'portal') desc, p.entry_day desc nulls last, p.stat_value desc, p.id
    limit p_size offset greatest(0, (p_page - 1) * p_size)
  ) t
$$;

create function tpi_count(p_day int, f jsonb) returns int
language sql stable security invoker set search_path = public as $$
  select count(*)::int from tpi_filtered(p_day, f)
$$;

create function tpi_members(p_day int, f jsonb) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(t.id), '[]'::jsonb) from (select p.id from tpi_filtered(p_day, f) p order by p.id) t
$$;

create function tpi_cards(p_day int, p_ids text[]) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(p)), '[]'::jsonb) from tpi_cur(p_day) p where p.id = any (p_ids)
$$;

create function tpi_feed(p_day int, p_all boolean, p_teams text[], p_aths text[], p_limit int) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    with ev as (
      select case e.type when 'agent_change' then (case when e.agent is null then 'agent_left' else 'agent_signed' end) else e.type end as kind,
        e.day, e.athlete_id, e.agent, null::text as method, a.school_id as from_id, null::text as to_id
      from events e join athletes a on a.id = e.athlete_id where e.day <= p_day
      union all
      select 'committed', r.day, l.athlete_id, null, l.method, a.school_id, r.fields->>'school_id'
      from tpi_links_eff() l join source_records r on r.id = l.record_id join athletes a on a.id = l.athlete_id where r.day <= p_day
    )
    select ev.kind, ev.day, ev.athlete_id, a.first, a.last, a.sport, a."position", a.cls, coalesce(fs.name, a.juco_school) as from_name, ts.name as to_name,
      ev.agent, ev.method, ev.from_id, ev.to_id
    from ev join athletes a on a.id = ev.athlete_id left join schools fs on fs.id = ev.from_id left join schools ts on ts.id = ev.to_id
    where (p_all or ev.from_id = any (p_teams) or ev.to_id = any (p_teams) or ev.athlete_id = any (p_aths))
    order by ev.day desc, ev.athlete_id limit p_limit
  ) t
$$;

create function tpi_profile_recs(p_day int, p_id text) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select r.feed, r.day, r.fields, r.id as record_id, (r.athlete_id is null) as arrival from source_records r
    where r.accepted and r.day <= p_day and (r.athlete_id = p_id or r.id in (select record_id from tpi_links_eff() where athlete_id = p_id))
    order by r.day
  ) t
$$;

create function tpi_insights(p_day int) returns jsonb
language sql stable security invoker set search_path = public as $$
  with p as materialized (select * from tpi_cur(p_day)),
  d as (select commit_day - entry_day as d from p where status = 'committed' and entry_day is not null)
  select jsonb_build_object(
    'tot', (select to_jsonb(x) from (
      select count(*) filter (where status in ('portal','committed'))::int as entered, count(*) filter (where status = 'committed')::int as committed,
        count(*) filter (where status = 'portal')::int as in_portal,
        (select count(*)::int from events where type = 'withdrew' and day <= p_day) as withdrawn,
        count(*) filter (where status in ('portal','committed') and agent is not null)::int as with_agent from p) x),
    'byDay', (select coalesce(jsonb_agg(to_jsonb(x)), '[]'::jsonb) from (
      select day, count(*)::int as n from events where type = 'entered' and day between 1 and p_day group by day order by day) x),
    'before', (select count(*)::int from events where type = 'entered' and day < 1),
    'conf', (select coalesce(jsonb_agg(to_jsonb(x)), '[]'::jsonb) from (
      select c.id, c.name,
        (select count(*)::int from p join schools s on s.id = p.school_id where s.conf_id = c.id and p.status in ('portal','committed')) as "left",
        (select count(*)::int from p join schools s on s.id = p.cur_school_id where s.conf_id = c.id and p.status = 'committed') as arrived
      from conferences c order by c.id) x),
    'flow', (select coalesce(jsonb_agg(to_jsonb(x)), '[]'::jsonb) from (
      select fc.name as from_name, tc.name as to_name, count(*)::int as n from p
      join schools fs on fs.id = p.school_id join schools ts on ts.id = p.cur_school_id
      join conferences fc on fc.id = fs.conf_id join conferences tc on tc.id = ts.conf_id
      where p.status = 'committed' group by 1, 2 order by n desc) x),
    'pos', (select coalesce(jsonb_agg(to_jsonb(x)), '[]'::jsonb) from (
      select sport, "position", count(*) filter (where status in ('portal','committed'))::int as entered,
        count(*) filter (where status = 'committed')::int as committed, count(*) filter (where status = 'portal')::int as in_portal
      from p group by 1, 2 having count(*) filter (where status in ('portal','committed')) > 0 order by entered desc, sport, "position") x),
    'ttc', (select to_jsonb(x) from (
      select count(*)::int as n, avg(d)::float8 as avg, percentile_cont(0.5) within group (order by d)::float8 as median,
        count(*) filter (where d <= 3)::int as b1, count(*) filter (where d between 4 and 7)::int as b2, count(*) filter (where d between 8 and 14)::int as b3, count(*) filter (where d > 14)::int as b4 from d) x)
  )
$$;

create function tpi_team_counts(p_day int) returns jsonb
language sql stable security invoker set search_path = public as $$
  with p as materialized (select * from tpi_cur(p_day))
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select s.id, (select count(*)::int from p where p.school_id = s.id and p.status in ('portal','committed')) as dep,
      (select count(*)::int from p where p.cur_school_id = s.id and p.status = 'committed') as arr
    from schools s
  ) t
$$;

create function tpi_needs(p_day int) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select p.cur_school_id as school, p.sport, p."position", count(*)::int as n from tpi_cur(p_day) p
    where p.cur_school_id is not null and p.elig_left >= 1 group by 1, 2, 3
  ) t
$$;

create function tpi_fit_pool(p_day int, p_sport text, p_positions text[], p_school text) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select p.* from tpi_cur(p_day) p
    where p.status = 'portal' and p.sport = p_sport and p."position" = any (p_positions) and p.elig_left >= 1 and coalesce(p.school_id, '') <> p_school
    order by case p.prod when 'Elite' then 0 when 'High' then 1 when 'Solid' then 2 else 3 end, p.elig_left desc, p.stat_value desc
  ) t
$$;

create function tpi_roster(p_day int, p_school text, p_sport text) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select p."position", p.cls, count(*)::int as n from tpi_cur(p_day) p where p.cur_school_id = p_school and p.sport = p_sport group by 1, 2
  ) t
$$;

create function tpi_moves(p_day int, p_school text) returns jsonb
language sql stable security invoker set search_path = public as $$
  with p as materialized (select * from tpi_cur(p_day))
  select jsonb_build_object(
    'departures', (select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (select p.* from p where p.school_id = p_school and p.status in ('portal','committed') order by p.entry_day desc, p.id) t),
    'arrivals', (select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (select p.* from p where p.cur_school_id = p_school and p.status = 'committed' order by p.commit_day desc, p.id) t)
  )
$$;

create function tpi_feed_summary(p_day int) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select feed, max(run_day)::int as last_run, count(*) filter (where accepted)::int as accepted, count(*) filter (where not accepted)::int as rejected,
      count(*) filter (where run_day = (select max(run_day) from source_records s2 where s2.feed = r.feed and s2.run_day <= p_day))::int as last_rows
    from source_records r where run_day <= p_day group by feed
  ) t
$$;

create function tpi_runs(p_day int, p_limit int) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select feed, run_day, count(*)::int as rows_in, count(*) filter (where accepted)::int as accepted, count(*) filter (where not accepted)::int as rejected
    from source_records where run_day <= p_day group by feed, run_day order by run_day desc, feed limit p_limit
  ) t
$$;

create function tpi_reject_reasons(p_day int) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select reject_reason as reason, count(*)::int as n from source_records where not accepted and run_day <= p_day group by 1 order by n desc
  ) t
$$;

create function tpi_recent_rejects(p_day int) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select feed, day, fields->>'row_id' as row_id, trim(coalesce(fields->>'first', '') || ' ' || coalesce(fields->>'last', '')) as name, reject_reason as reason
    from source_records where not accepted and run_day <= p_day order by run_day desc, id desc limit 12
  ) t
$$;

create function tpi_coverage(p_day int) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select feed, count(*)::int as rows,
      round(100.0 * count(*) filter (where coalesce(fields->>'first', '') <> '') / nullif(count(*), 0))::int as first,
      round(100.0 * count(*) filter (where coalesce(fields->>'last', '') <> '') / nullif(count(*), 0))::int as last,
      round(100.0 * count(*) filter (where coalesce(fields->>'sport', '') <> '') / nullif(count(*), 0))::int as sport,
      round(100.0 * count(*) filter (where coalesce(fields->>'position', '') <> '') / nullif(count(*), 0))::int as "position",
      round(100.0 * count(*) filter (where coalesce(fields->>'class', '') <> '') / nullif(count(*), 0))::int as class,
      round(100.0 * count(*) filter (where coalesce(fields->>'height', '') <> '') / nullif(count(*), 0))::int as height,
      round(100.0 * count(*) filter (where coalesce(fields->>'weight', '') <> '') / nullif(count(*), 0))::int as weight,
      round(100.0 * count(*) filter (where coalesce(fields->>'home_town', '') <> '') / nullif(count(*), 0))::int as home_town,
      round(100.0 * count(*) filter (where coalesce(fields->>'previous_school', '') <> '') / nullif(count(*), 0))::int as previous_school,
      round(100.0 * count(*) filter (where coalesce(fields->>'agent', '') <> '') / nullif(count(*), 0))::int as agent
    from source_records where accepted and run_day <= p_day group by feed order by feed
  ) t
$$;

create function tpi_provider(p_day int) returns jsonb
language sql stable security invoker set search_path = public as $$
  with p as materialized (select * from tpi_cur(p_day)),
  m as (
    select pr.first, pr.last, pr.sport, pr.position as t_pos, pr.height as t_h, pr.agent as t_agent, p.id as pid, p."position" as o_pos, p.height as o_h, p.agent as o_agent
    from provider_records pr left join p on lower(p.first) = lower(pr.first) and lower(p.last) = lower(pr.last) and p.sport = pr.sport
  )
  select jsonb_build_object(
    'sum', (select to_jsonb(x) from (
      select count(*)::int as total, count(pid)::int as matched, count(*) filter (where pid is null)::int as adds,
        count(*) filter (where pid is not null and t_h is not null and t_h <> o_h)::int as dis_height,
        count(*) filter (where pid is not null and t_pos is not null and t_pos <> o_pos)::int as dis_position,
        count(*) filter (where pid is not null and t_agent is not null and o_agent is not null and t_agent <> o_agent)::int as dis_agent,
        count(*) filter (where pid is not null and t_agent is not null and o_agent is null)::int as fills_agent from m) x),
    'samples', (select coalesce(jsonb_agg(to_jsonb(x)), '[]'::jsonb) from (
      select first || ' ' || last as name, sport, f.field, f.ours, f.theirs from m,
        lateral (values ('height', o_h::text, t_h::text, pid is not null and t_h is not null and t_h <> o_h),
                        ('position', o_pos, t_pos, pid is not null and t_pos is not null and t_pos <> o_pos),
                        ('agent', o_agent, t_agent, pid is not null and t_agent is not null and o_agent is not null and t_agent <> o_agent)) as f(field, ours, theirs, bad)
      where f.bad order by last, first limit 14) x)
  )
$$;

create function tpi_review_queue(p_day int) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select i.record_id, r.day, r.fields, i.candidates, d.verdict, d.athlete_id as decided_athlete, s.name as dest_name
    from review_items i join source_records r on r.id = i.record_id
    left join decisions d on d.visitor = auth.uid() and d.record_id = i.record_id
    left join schools s on s.id = r.fields->>'school_id'
    where r.day <= p_day order by (d.verdict is not null), r.day desc, i.record_id
  ) t
$$;

create function tpi_review_suggest(p_record text) returns jsonb
language sql stable security invoker set search_path = public as $$
  select coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) from (
    select r.fields, i.candidates, r.day,
      (select coalesce(jsonb_agg(jsonb_build_object('id', a.id, 'first', a.first, 'last', a.last, 'position', a."position", 'cls', a.cls, 'height', a.height,
        'home_town', a.home_town, 'origin', coalesce(s.name, a.juco_school))), '[]'::jsonb)
       from athletes a left join schools s on s.id = a.school_id
       where a.id in (select c->>'athlete_id' from jsonb_array_elements(i.candidates) c)) as cands
    from review_items i join source_records r on r.id = i.record_id where i.record_id = p_record
  ) t
$$;

create function tpi_accuracy(p_day int) returns jsonb
language sql stable security definer set search_path = public as $$
  with me as (select auth.uid() as uid),
  ar as (
    select r.id, t.athlete_id as truth, t.trap from source_records r join truth_key t on t.record_id = r.id
    where r.feed = 'roster' and r.athlete_id is null and r.accepted and r.day <= p_day
  ), got as (
    select ar.id, l.athlete_id as g, ar.truth, ar.trap, 'rule' as m from ar join links l on l.record_id = ar.id
    union all
    select ar.id, d.athlete_id, ar.truth, ar.trap, 'appr' from ar join decisions d on d.record_id = ar.id and d.visitor = (select uid from me) and d.verdict = 'merge'
  )
  select to_jsonb(x) from (select
    (select count(*)::int from ar) as arrivals,
    (select count(*)::int from ar where truth is not null) as should_link,
    (select count(*)::int from got where m = 'rule') as rule_links,
    (select count(*)::int from got where m = 'rule' and g = truth) as rule_correct,
    (select count(*)::int from got where m = 'appr') as appr_links,
    (select count(*)::int from got where m = 'appr' and g = truth) as appr_correct,
    (select count(*)::int from review_items i join ar on ar.id = i.record_id) as queued,
    (select count(*)::int from decisions d join ar on ar.id = d.record_id where d.visitor = (select uid from me)) as decided,
    (select count(*)::int from ar where trap in ('brother','other_sport','namesake')) as trap_cases,
    (select count(*)::int from got where trap in ('brother','other_sport','namesake') and g <> truth) as trap_wrong,
    (select count(*)::int from ar where truth is null and id not in (select id from got)) as unlinked_not_in_portal
  where (select uid from me) is not null) x
$$;

create function tpi_advance(p_max int) returns int
language sql volatile security invoker set search_path = public as $$
  update visitors set day = least(day + 1, p_max) where id = auth.uid() returning day
$$;

create function tpi_reset() returns void
language plpgsql volatile security invoker set search_path = public as $$
begin
  delete from decisions where visitor = auth.uid();
  delete from lists where visitor = auth.uid();
  delete from notes where visitor = auth.uid();
  delete from follows where visitor = auth.uid();
  update visitors set day = 1 where id = auth.uid();
end $$;

do $$
declare f record;
begin
  for f in select p.oid::regprocedure as sig from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and p.proname like 'tpi\_%' loop
    execute format('revoke all on function %s from public, anon', f.sig);
    execute format('grant execute on function %s to authenticated, service_role', f.sig);
  end loop;
end $$;
