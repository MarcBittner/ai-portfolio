with m as (
    select source, source_key, sf_id from {{ ref('int_identity_map') }} where sf_id is not null
),

billing as (
    select m.sf_id, sum(s.mrr) filter (where s.status = 'active') * 12 as arr,
        count(*) filter (where s.status = 'cancelled') as cancelled
    from {{ ref('stg_subscriptions') }} as s
    inner join m on m.source = 'Maxio' and m.source_key = s.subscription_id
    group by m.sf_id
),

finance as (
    select m.sf_id, sum(i.amount) filter (where i.status = 'open' and i.due_on < date '2026-03-02') as overdue_amount
    from {{ ref('stg_invoices') }} as i
    inner join m on m.source = 'NetSuite' and m.source_key = i.invoice_id
    group by m.sf_id
),

payments as (
    select m.sf_id, sum(p.amount) filter (where p.status = 'paid') as collected,
        count(*) filter (where p.status = 'failed') as failed_payments
    from {{ ref('stg_payments') }} as p
    inner join m on m.source = 'Stripe' and m.source_key = p.payment_id
    group by m.sf_id
),

calls as (
    select m.sf_id, max(c.called_on) as last_call, arg_max(c.topic, c.called_on) as last_call_topic
    from {{ source('raw', 'gong_calls') }} as c
    inner join m on m.source = 'Gong' and m.source_key = c.id
    group by m.sf_id
),

tickets as (
    select m.sf_id, count(*) filter (where t.status = 'open') as open_tickets,
        arg_max(t.subject, t.opened_on) as last_ticket
    from {{ source('raw', 'support_tickets') }} as t
    inner join m on m.source = 'Help desk' and m.source_key = t.id
    group by m.sf_id
),

usage as (
    select m.sf_id, max(u.login_days_30) as login_days_30
    from {{ source('raw', 'product_usage') }} as u
    inner join m on m.source = 'Product' and m.source_key = u.id
    group by m.sf_id
),

joined as (
    select
        a.id as sf_id,
        a.name,
        a.owner_team,
        coalesce(billing.arr, 0) as arr,
        a.crm_arr,
        coalesce(billing.cancelled, 0) as cancelled_subscriptions,
        coalesce(finance.overdue_amount, 0) as overdue_amount,
        coalesce(payments.collected, 0) as collected,
        coalesce(payments.failed_payments, 0) as failed_payments,
        coalesce(usage.login_days_30, 0) as login_days_30,
        coalesce(tickets.open_tickets, 0) as open_tickets,
        tickets.last_ticket,
        calls.last_call,
        calls.last_call_topic
    from {{ source('raw', 'sf_accounts') }} as a
    left join billing on a.id = billing.sf_id
    left join finance on a.id = finance.sf_id
    left join payments on a.id = payments.sf_id
    left join usage on a.id = usage.sf_id
    left join tickets on a.id = tickets.sf_id
    left join calls on a.id = calls.sf_id
)

select
    *,
    concat_ws(', ',
        case when failed_payments > 0 then 'payment failed' end,
        case when overdue_amount > 0 then 'invoice overdue' end,
        case when login_days_30 < 8 then 'barely signing in' end,
        case when open_tickets >= 2 then 'tickets piling up' end
    ) as attention
from joined
