with sources as (
  select (select sum(net_of_discount_usd) from {{ ref('stg_store_orders') }})
       + (select sum(gross_usd) from {{ ref('stg_market_orders') }})
       + (select sum(amount_usd - deduction_usd) from {{ ref('stg_erp_invoices') }})
       - (select sum(amount_usd) from {{ ref('stg_refunds') }}) as total
)
select total from sources
where total <> (select sum(net_revenue_usd) from {{ ref('revenue_monthly') }})
