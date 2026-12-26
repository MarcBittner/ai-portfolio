-- From the CRM's number to billing's number, one correction after another, for each firm.
-- Step n uses billing's value for each field up to n and the CRM's value for the rest.
with crm_read as (
  select *, row_number() over (partition by billing_id order by account_id) as copy_no from crm
),
pairs as (
  select
    b.billing_id as key, c.account_id, b.billing_id, coalesce(c.firm, b.firm) as firm,
    c.account_id is not null as in_crm, true as in_billing, false as copy,
    c.status c_status, c.start_date c_start, c.end_date c_end, c.period c_period, c.currency c_currency, c.price c_price, c.seats c_seats,
    b.status b_status, b.start_date b_start, b.end_date b_end, b.period b_period, b.currency b_currency, b.price b_price, b.seats b_seats
  from billing b
  left join crm_read c on c.billing_id = b.billing_id and c.copy_no = 1
  union all
  select
    c.account_id, c.account_id, null, c.firm,
    true, false, b.billing_id is not null,
    c.status, c.start_date, c.end_date, c.period, c.currency, c.price, c.seats,
    'none', null, null, c.period, c.currency, c.price, c.seats
  from crm_read c
  left join billing b on b.billing_id = c.billing_id
  where b.billing_id is null or c.copy_no > 1
),
stepped as (
  select
    p.*, s.n, s.cause,
    case when s.n >= 1 then b_status else coalesce(c_status, 'none') end as status,
    case when s.n >= 1 then b_end else c_end end as end_date,
    case when s.n >= 2 then b_start else c_start end as start_date,
    case when s.n >= 5 or not in_crm then b_currency else c_currency end as currency,
    case when s.n >= 6 or not in_crm then b_period else c_period end as period,
    case when s.n >= 7 or not in_crm then b_price else c_price end as price,
    case when s.n >= 8 or not in_crm then b_seats else c_seats end as seats,
    s.n >= 3 or $read_period as reads_period,
    s.n >= 4 or $read_currency as reads_currency
  from pairs p
  cross join (values (0, 'start'), (1, 'ended'), (2, 'start_date'), (3, 'layer_period'), (4, 'layer_currency'),
                     (5, 'currency'), (6, 'period'), (7, 'price'), (8, 'seats')) s(n, cause)
),
valued as (
  select
    s.*,
    status = 'active' and start_date <= $today and (end_date is null or end_date > $today) as live,
    r.usd
  from stepped s
  left join rates r on r.currency = s.currency
),
money as (
  select
    *,
    case when coalesce(live, false)
      then round(seats * price
        / case when reads_period and period = 'year' then 12 else 1 end
        * case when reads_currency then usd else 1 end, 2)
      else 0 end::decimal(28, 2) as mrr
  from valued
)
select
  key, account_id, billing_id, firm, in_crm, in_billing, copy, n, cause, mrr,
  mrr - coalesce(lag(mrr) over (partition by key order by n), mrr) as change,
  live,
  -- A field can differ without moving the amount. An agent that reads the field is still wrong.
  case cause
    when 'ended' then in_crm and in_billing and (c_status = 'active' and (c_end is null or c_end > $today)) <> (b_status = 'active' and (b_end is null or b_end > $today))
    when 'start_date' then in_crm and in_billing and c_start is distinct from b_start
    when 'layer_period' then in_crm and in_billing and not $read_period and c_period = 'year'
    when 'layer_currency' then in_crm and in_billing and not $read_currency and c_currency <> 'USD'
    when 'currency' then in_crm and in_billing and c_currency <> b_currency
    when 'period' then in_crm and in_billing and c_period <> b_period
    when 'price' then in_crm and in_billing and c_price <> b_price
    when 'seats' then in_crm and in_billing and c_seats <> b_seats
    else false
  end as differs
from money
order by key, n
