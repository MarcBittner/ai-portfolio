-- One definition of net revenue: what the company keeps from a sale, before its own costs.
-- Retail counts what retailers are invoiced less their deductions, never the shelf price.
select 'sale:' || order_id as line_id, order_date as revenue_date, 'online store' as channel,
       net_of_discount_usd as net_revenue_usd
from {{ ref('stg_store_orders') }}
union all
select 'sale:' || order_id, order_date, 'marketplace', gross_usd
from {{ ref('stg_market_orders') }}
union all
select 'invoice:' || invoice_id, invoice_date, 'retail', amount_usd - deduction_usd
from {{ ref('stg_erp_invoices') }}
union all
select 'refund:' || refund_id, refund_date, channel, -amount_usd
from {{ ref('stg_refunds') }}
