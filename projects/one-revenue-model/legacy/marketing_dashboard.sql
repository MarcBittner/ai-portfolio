-- Legacy job behind the marketing dashboard: online revenue, used for return on ad spend.
select sum(usd) from (
  select gross_usd as usd from raw.store_orders where strftime(ordered_at, '%Y-%m') = $month
  union all select gross_usd from raw.market_orders where strftime(ordered_at, '%Y-%m') = $month
)
