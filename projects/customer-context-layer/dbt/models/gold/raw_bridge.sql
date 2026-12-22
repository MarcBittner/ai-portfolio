-- The "no identity layer" baseline: every source record counts as its own customer.
select record_id, record_id as person_id from {{ ref('records') }}
