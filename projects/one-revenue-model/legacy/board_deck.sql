-- Legacy job behind the board deck: total revenue.
select sum(usd) from (
  select gross_usd - discount_usd + tax_usd + shipping_usd as usd from raw.store_orders where strftime(ordered_at, '%Y-%m') = $month
  union all select gross_usd - fee_usd from raw.market_orders where strftime(ordered_at, '%Y-%m') = $month
  union all select amount_usd from raw.erp_invoices where strftime(invoice_date, '%Y-%m') = $month
)
