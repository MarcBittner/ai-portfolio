-- One row says which generated data set is loaded, so a new one replaces the old at the next start.
create table seed_info (version text primary key);
alter table seed_info enable row level security;
revoke all on seed_info from anon, authenticated;
grant all on seed_info to service_role;

-- The athlete row already holds the pre-transfer winner of "roster, then portal, then JUCO, then high school".
-- A linked roster listing is newer and from the most trusted feed, so its values win.
create or replace function tpi_cur(p_day int) returns setof tpi_p
language sql stable security invoker set search_path = public as $$
  with commits as (
    select distinct on (l.athlete_id) l.athlete_id, l.method, r.id as record_id, r.day as commit_day, r.fields->>'school_id' as dest
    from tpi_links_eff() l join source_records r on r.id = l.record_id where r.day <= p_day order by l.athlete_id, r.day
  ),
  listing as (
    select distinct on (l.athlete_id) l.athlete_id, r.fields as f
    from tpi_links_eff() l join source_records r on r.id = l.record_id where r.day <= p_day order by l.athlete_id, r.day desc
  ),
  lastev as (
    select distinct on (athlete_id) athlete_id, type, day as ev_day from events where type in ('entered','withdrew') and day <= p_day order by athlete_id, day desc, id desc
  ),
  agents as (
    select distinct on (athlete_id) athlete_id, agent from events where type = 'agent_change' and day <= p_day order by athlete_id, day desc, id desc
  ),
  c0 as (
    select a.id, a.first, a.last, a.sport, coalesce(li.f->>'position', a."position") as "position", coalesce(li.f->>'class', a.cls) as cls, a.redshirt, a.elig_left,
      coalesce((li.f->>'height')::int, a.height) as height, coalesce((li.f->>'weight')::int, a.weight) as weight, coalesce(li.f->>'home_town', a.home_town) as home_town,
      a.home_state, a.school_id, a.juco_school, a.stat_label, a.stat_value, a.prod, a.agent_base, a.hs_school, a.decoy,
      le.type as last_type, case when le.type = 'entered' then le.ev_day end as entry_day, c.commit_day, c.dest, c.method as link_method, c.record_id as commit_record,
      case when c.dest is not null and le.type = 'entered' then 'committed' when le.type = 'entered' then 'portal' else 'rostered' end as status,
      case when c.dest is not null and le.type = 'entered' then c.dest when le.type = 'entered' then null else a.school_id end as cur_school_id,
      case when ag.athlete_id is not null then ag.agent else a.agent_base end as agent
    from athletes a
    left join lastev le on le.athlete_id = a.id
    left join commits c on c.athlete_id = a.id and le.type = 'entered'
    left join listing li on li.athlete_id = a.id
    left join agents ag on ag.athlete_id = a.id
    where a.school_id is not null or le.type is not null
  )
  select c0.*, s.conf_id, s.name, os.name, os.conf_id
  from c0 left join schools s on s.id = c0.cur_school_id left join schools os on os.id = c0.school_id
$$;

create or replace function tpi_filtered(p_day int, f jsonb) returns setof tpi_p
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
    and (not f ? 'weight_min' or p.weight >= (f->>'weight_min')::int)
    -- Per-game stats are stored in tenths; the filter is typed in the unit on screen.
    and (not f ? 'stat_min' or p.stat_value >= (f->>'stat_min')::int * case when p.stat_label like '% a game' then 10 else 1 end)
    and (f->>'agent' is distinct from 'yes' or p.agent is not null)
    and (f->>'agent' is distinct from 'no' or p.agent is null)
    and (not f ? 'q' or (p.first || ' ' || p.last) ilike '%' || replace(replace(replace(f->>'q', '%', ''), '_', ''), '\', '') || '%')
    and (not f ? 'school' or p.cur_school_id = f->>'school' or p.school_id = f->>'school')
    and (not f ? 'prod' or p.prod = any (array(select jsonb_array_elements_text(f->'prod'))))
$$;

create or replace function tpi_accuracy(p_day int) returns jsonb
language sql stable security definer set search_path = public as $$
  with me as (select auth.uid() as uid),
  ar as (
    select r.id, t.athlete_id as truth, t.trap in ('brother','other_sport','namesake','brother_initial','newcomer') as trap
    from source_records r join truth_key t on t.record_id = r.id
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
    (select count(*)::int from ar where trap) as trap_cases,
    (select count(*)::int from got where trap and g is distinct from truth) as trap_wrong,
    (select count(*)::int from ar where truth is null and id not in (select id from got)) as unlinked_not_in_portal
  where (select uid from me) is not null) x
$$;
