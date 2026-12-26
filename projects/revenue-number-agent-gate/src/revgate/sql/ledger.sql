-- Billing against the ledger. A booking is explained only when one known mistake gives the booked amount.
with due as (
  select
    b.billing_id, b.firm, b.period, b.currency,
    b.status = 'active' and b.start_date <= $today and (b.end_date is null or b.end_date > $today) as live,
    b.seats * b.price / case when b.period = 'year' then 12 else 1 end as local_amount,
    r.usd, r.usd_last_month
  from billing b
  left join rates r on r.currency = b.currency
),
booked as (
  select billing_id, sum(amount_usd)::decimal(14, 2) as amount from ledger group by billing_id
),
joined as (
  select
    coalesce(d.billing_id, k.billing_id) as billing_id, d.firm, coalesce(d.live, false) as live, d.period, d.currency,
    round(case when d.live then d.local_amount * d.usd else 0 end, 2)::decimal(14, 2) as due,
    coalesce(k.amount, 0)::decimal(14, 2) as booked,
    d.local_amount, d.usd, d.usd_last_month
  from due d
  full join booked k on k.billing_id = d.billing_id
),
guesses as (
  select j.billing_id, m.mistake, m.parts,
    round(case m.mistake
      when 'nothing_booked' then 0
      when 'old_rate' then local_amount * usd_last_month
      when 'not_converted' then local_amount
      when 'whole_year' then local_amount * usd * 12
      when 'booked_twice' then local_amount * usd * 2
      when 'old_rate+booked_twice' then local_amount * usd_last_month * 2
      when 'not_converted+booked_twice' then local_amount * 2
      when 'old_rate+whole_year' then local_amount * usd_last_month * 12
      when 'not_converted+whole_year' then local_amount * 12
      when 'ended_still_booked' then local_amount * usd
    end, 2)::decimal(14, 2) as would_be
  from joined j
  cross join (values ('nothing_booked', 1), ('old_rate', 1), ('not_converted', 1), ('whole_year', 1), ('booked_twice', 1),
    ('old_rate+booked_twice', 2), ('not_converted+booked_twice', 2), ('old_rate+whole_year', 2), ('not_converted+whole_year', 2),
    ('ended_still_booked', 1)) m(mistake, parts)
  where case
    when m.mistake = 'ended_still_booked' then not j.live
    when m.mistake like '%whole_year' then j.live and j.period = 'year'
    else j.live end
),
hits as (
  select g.billing_id, g.mistake, rank() over (partition by g.billing_id order by g.parts) as place
  from guesses g join joined j using (billing_id)
  where abs(j.due - j.booked) > $tolerance and abs(g.would_be - j.booked) <= $tolerance
)
select
  j.billing_id, j.firm, j.due, j.booked, j.due - j.booked as gap, abs(j.due - j.booked) <= $tolerance as agrees,
  coalesce((select list(h.mistake order by h.mistake) from hits h where h.billing_id = j.billing_id and h.place = 1), []) as mistakes
from joined j
order by j.billing_id
