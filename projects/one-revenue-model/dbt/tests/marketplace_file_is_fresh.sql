-- The marketplace must have sales up to the last day of the newest month the store has.
select max(ordered_at)::date as newest_sale
from {{ source('raw', 'market_orders') }}
having max(ordered_at)::date < (select max(ordered_at)::date from {{ source('raw', 'store_orders') }})
