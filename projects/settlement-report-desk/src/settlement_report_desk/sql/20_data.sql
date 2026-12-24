INSERT INTO bi.dim_program VALUES
  (1, 'Cedar Payroll Card', 'Prepaid payroll'),
  (2, 'Harbor Gift Card', 'Prepaid gift'),
  (3, 'Juniper Refund Card', 'Tax refund'),
  (4, 'Larkspur Health Card', 'Benefits'),
  (5, 'Marlin Gig Payout', 'Instant payout'),
  (6, 'Quarry Commuter Card', 'Transit benefit');
INSERT INTO bi.dim_category VALUES (1, 'Grocery'), (2, 'Fuel'), (3, 'Pharmacy'), (4, 'Dining'), (5, 'Transit'), (6, 'Retail');
INSERT INTO bi.dim_date
  SELECT d::date, date_trunc('month', d)::date, to_char(d, 'Dy')
  FROM generate_series(date '2026-10-01', date '2026-11-15', interval '1 day') d;

CREATE TEMP TABLE truth AS
  SELECT ref, p AS program_key, 1 + h % 6 AS category_key, n,
         d::date + make_interval(hours => (h / 7) % 24, mins => (h / 11) % 60) AS authorized_at,
         (CASE WHEN n % 53 = 0 THEN -1 ELSE 1 END) * (250 + (h / 13) % 14000)::bigint AS amount_cents
  FROM (
    SELECT p, d, n, ref, ('x' || substr(md5(ref), 1, 7))::bit(28)::int AS h
    FROM generate_series(1, 6) p
    CROSS JOIN generate_series(date '2026-10-01', date '2026-11-14', interval '1 day') d
    CROSS JOIN LATERAL generate_series(1, 110 + p * 8) n
    CROSS JOIN LATERAL (SELECT format('PR-%s-%s-%s', p, to_char(d, 'MMDD'), lpad(n::text, 4, '0')) AS ref) r
  ) x;

INSERT INTO bi.processor_file_line
  SELECT ref, program_key, authorized_at::date, amount_cents FROM truth;

-- Planted faults: a late posting job, two files loaded twice, reversals that never reached the ledger.
INSERT INTO bi.fact_card_txn (processor_ref, program_key, category_key, authorized_at, posted_date, amount_cents)
  SELECT ref, program_key, category_key, authorized_at,
         authorized_at::date + CASE WHEN authorized_at::date IN ('2026-10-05', '2026-10-19', '2026-11-02')
                                     AND extract(hour FROM authorized_at) >= 22 THEN 1 ELSE 0 END,
         amount_cents
  FROM truth
  WHERE NOT (amount_cents < 0 AND (program_key, authorized_at::date) IN
             ((3, date '2026-10-09'), (5, date '2026-10-23'), (1, date '2026-11-05')))
  ORDER BY authorized_at, ref;

INSERT INTO bi.fact_card_txn (processor_ref, program_key, category_key, authorized_at, posted_date, amount_cents)
  SELECT ref, program_key, category_key, authorized_at, authorized_at::date, amount_cents
  FROM truth
  WHERE n <= 25 AND (program_key, authorized_at::date) IN ((2, date '2026-10-14'), (4, date '2026-10-30'))
  ORDER BY ref;

DROP TABLE truth;

CREATE INDEX fact_card_txn_program_day ON bi.fact_card_txn (program_key, posted_date) INCLUDE (amount_cents);
