with ids as (
  select record_id, 'email' as id_type, email as id_value from {{ ref('records') }} where email is not null
  union all
  select record_id, 'phone', phone from {{ ref('records') }} where phone is not null
)
-- One link per record to the first record holding the same identifier keeps the graph small.
select a.record_id as record_a, h.anchor as record_b, 'same ' || a.id_type as reason
from ids a
join (select id_type, id_value, min(record_id) as anchor from ids group by 1, 2) h using (id_type, id_value)
where a.record_id <> h.anchor
