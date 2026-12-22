-- Probabilistic pairs: an email-platform profile against a CRM contact that shares no identifier.
with linked as (
  select distinct e.record_b as record_a from {{ ref('deterministic_edges') }} e
  where e.record_a like 'esp:%' and e.record_b like 'crm:%'
  union
  select distinct e.record_a from {{ ref('deterministic_edges') }} e
  where e.record_a like 'crm:%' and e.record_b like 'esp:%'
),
pairs as (
  select c.record_id as record_a, s.record_id as record_b,
         c.first_name || ' ' || c.last_name as name_a, s.first_name || ' ' || s.last_name as name_b,
         c.email as email_a, s.email as email_b,
         lower(c.first_name) as fa, lower(s.first_name) as fb,
         jaro_winkler_similarity(lower(c.last_name), lower(s.last_name)) as last_sim,
         c.postcode = s.postcode as same_postcode
  from {{ ref('stg_crm') }} c
  join {{ ref('stg_subscribers') }} s
    on (c.postcode = s.postcode or lower(c.last_name) = lower(s.last_name))
   and c.email is distinct from s.email
),
scored as (
  select p.*,
         case when fa = fb then 1.0
              when n.formal is not null then 0.9
              when length(fb) = 1 and left(fa, 1) = fb then 0.6
              else jaro_winkler_similarity(fa, fb) end as first_sim
  from pairs p
  left join {{ ref('nicknames') }} n on n.formal = p.fa and n.short = p.fb
)
,
kept as (
  select record_a, record_b, name_a, name_b, email_a, email_b, same_postcode,
         round(0.45 * first_sim + 0.25 * last_sim + 0.30 * same_postcode::int, 3) as score
  from scored
  where 0.45 * first_sim + 0.25 * last_sim + 0.30 * same_postcode::int >= 0.70
)
-- A contact with two competing email profiles is never merged by score alone (parent and child, for one).
select k.*,
       count(*) over (partition by record_a) > 1 or record_a in (select record_a from linked) as conflict
from kept k
