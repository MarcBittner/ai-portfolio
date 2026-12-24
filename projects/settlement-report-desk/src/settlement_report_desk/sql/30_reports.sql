-- Every ledger or processor line that makes a program-day differ, with its effect on that day.
CREATE FUNCTION bi.line_issues(p_basis text)
RETURNS TABLE (program_key int, settle_date date, processor_ref text, reason text, effect_cents bigint)
LANGUAGE sql STABLE AS $$
  WITH ledger AS (
    SELECT t.processor_ref, min(t.program_key) AS program_key, count(*) AS copies, sum(t.amount_cents)::bigint AS cents,
           min(CASE WHEN p_basis = 'authorized' THEN t.authorized_at::date ELSE t.posted_date END) AS day
    FROM bi.fact_card_txn t GROUP BY t.processor_ref
  ), pair AS (
    SELECT coalesce(l.processor_ref, f.processor_ref) AS ref, coalesce(l.program_key, f.program_key) AS program_key,
           l.day AS ledger_day, f.settle_date AS file_day, l.cents AS ledger_cents, f.amount_cents AS file_cents, l.copies
    FROM ledger l FULL JOIN bi.processor_file_line f USING (processor_ref)
  )
  SELECT program_key, file_day, ref, 'Missing from ledger', -file_cents FROM pair WHERE ledger_day IS NULL
  UNION ALL
  SELECT program_key, ledger_day, ref, 'Not in processor file', ledger_cents FROM pair WHERE file_day IS NULL
  UNION ALL
  SELECT program_key, ledger_day, ref, 'Loaded twice', ledger_cents - file_cents
    FROM pair WHERE ledger_day = file_day AND copies > 1
  UNION ALL
  SELECT program_key, ledger_day, ref, 'Posted on a different day', ledger_cents FROM pair WHERE ledger_day <> file_day
  UNION ALL
  SELECT program_key, file_day, ref, 'Posted on a different day', -file_cents FROM pair WHERE ledger_day <> file_day
$$;

CREATE FUNCTION bi.tie_out(p_basis text)
RETURNS TABLE (program_key int, program_name text, settle_date date, ledger_count bigint, ledger_cents bigint,
               file_count bigint, file_cents bigint, diff_cents bigint, ties boolean)
LANGUAGE sql STABLE AS $$
  WITH l AS (
    SELECT t.program_key, CASE WHEN p_basis = 'authorized' THEN t.authorized_at::date ELSE t.posted_date END AS day,
           count(*) AS n, sum(t.amount_cents)::bigint AS cents
    FROM bi.fact_card_txn t GROUP BY 1, 2
  ), f AS (
    SELECT x.program_key, x.settle_date AS day, count(*) AS n, sum(x.amount_cents)::bigint AS cents
    FROM bi.processor_file_line x GROUP BY 1, 2
  )
  SELECT program_key, p.program_name, day, coalesce(l.n, 0), coalesce(l.cents, 0), coalesce(f.n, 0), coalesce(f.cents, 0),
         coalesce(l.cents, 0) - coalesce(f.cents, 0),
         coalesce(l.n, 0) = coalesce(f.n, 0) AND coalesce(l.cents, 0) = coalesce(f.cents, 0)
  FROM l FULL JOIN f USING (program_key, day) JOIN bi.dim_program p USING (program_key)
$$;

-- The report as it was inherited: two subqueries per program-day, and a cast that stops the index being used.
CREATE VIEW bi.program_day_legacy AS
  SELECT p.program_name, d.date_key,
         (SELECT count(*) FROM bi.fact_card_txn t
           WHERE t.program_key = p.program_key AND t.posted_date::text = d.date_key::text) AS txns,
         (SELECT sum(t.amount_cents) FROM bi.fact_card_txn t
           WHERE t.program_key = p.program_key AND t.posted_date::text = d.date_key::text) AS net_cents
  FROM bi.dim_program p CROSS JOIN bi.dim_date d
  WHERE d.date_key BETWEEN date '2026-10-01' AND date '2026-10-14';

CREATE VIEW bi.program_day_tuned AS
  SELECT p.program_name, t.posted_date AS date_key, count(*) AS txns, sum(t.amount_cents) AS net_cents
  FROM bi.fact_card_txn t JOIN bi.dim_program p USING (program_key)
  WHERE t.posted_date BETWEEN date '2026-10-01' AND date '2026-10-14'
  GROUP BY p.program_name, t.posted_date;

-- Kept unsafe on purpose so the demo can show the leak. It runs only as report_reader, in a read-only transaction.
CREATE FUNCTION bi.program_total_legacy(p_program text)
RETURNS TABLE (program_name text, txns bigint, net_cents numeric) LANGUAGE plpgsql STABLE AS $$
BEGIN
  RETURN QUERY EXECUTE
    'SELECT p.program_name, count(*), sum(t.amount_cents) FROM bi.fact_card_txn t JOIN bi.dim_program p USING (program_key)
     WHERE p.program_name = ''' || p_program || ''' GROUP BY p.program_name ORDER BY 1';
END $$;

CREATE FUNCTION bi.program_total(p_program text)
RETURNS TABLE (program_name text, txns bigint, net_cents numeric) LANGUAGE sql STABLE AS $$
  SELECT p.program_name, count(*), sum(t.amount_cents)
  FROM bi.fact_card_txn t JOIN bi.dim_program p USING (program_key)
  WHERE p.program_name = p_program GROUP BY p.program_name ORDER BY 1
$$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'report_reader') THEN CREATE ROLE report_reader NOLOGIN; END IF;
END $$;
GRANT USAGE ON SCHEMA bi TO report_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA bi TO report_reader;
ANALYZE;
