insert into ledger_entry (member_id, posted_at, amount_cents, kind)
select 'M-' || (3001 + n % 2000),
       timestamptz '2025-01-01 00:00Z' + (n * interval '150 seconds'),
       100 + (n * 37 % 9900),
       (array['deposit', 'card', 'transfer', 'repayment'])[1 + n % 4]
from generate_series(0, 99999) n;
analyze ledger_entry;
