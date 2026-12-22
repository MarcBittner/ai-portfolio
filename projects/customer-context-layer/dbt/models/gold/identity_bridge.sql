-- Connected components: each record takes the smallest record id it can reach.
with recursive links as (
  select record_a as a, record_b as b from {{ ref('identity_edges') }}
  union
  select record_b, record_a from {{ ref('identity_edges') }}
),
reach(record_id, root) as (
  select record_id, record_id from {{ ref('records') }}
  union
  select l.b, r.root from reach r join links l on l.a = r.record_id
)
select record_id, min(root) as person_id from reach group by record_id
