DROP SCHEMA IF EXISTS src, model CASCADE;
CREATE SCHEMA src;
CREATE SCHEMA model;

-- Staging, as the source systems hand it over (no foreign keys on purpose).
CREATE TABLE src.project (project_code text PRIMARY KEY, project_name text, practice text, project_manager text,
    contract_value numeric(12,2), budget_cost numeric(12,2), percent_complete numeric(4,2));
CREATE TABLE src.timesheet (batch_id text, project_code text, employee text, work_date date, hours numeric(8,2), cost_rate numeric(8,2));
CREATE TABLE src.expense (expense_no serial, project_code text, expense_date date, amount numeric(12,2));
CREATE TABLE src.invoice (invoice_no text, project_code text, invoice_date date, amount numeric(12,2));
CREATE TABLE src.general_ledger (journal_id serial PRIMARY KEY, period date, category text, project_code text,
    amount numeric(12,2), source text, memo text);

-- Reviewed corrections. The source rows are never edited.
CREATE TABLE src.excluded_batch (batch_id text PRIMARY KEY);
CREATE TABLE src.code_alias (raw_code text PRIMARY KEY, project_code text REFERENCES src.project);
CREATE TABLE src.included_accrual (journal_id int PRIMARY KEY REFERENCES src.general_ledger);

CREATE TABLE model.dim_project (project_key int GENERATED ALWAYS AS IDENTITY PRIMARY KEY, project_code text UNIQUE,
    project_name text, practice text, project_manager text, contract_value numeric(12,2), budget_cost numeric(12,2),
    percent_complete numeric(4,2));
CREATE TABLE model.dim_date (month_key date PRIMARY KEY, month_label text, year int, month_number int);
CREATE TABLE model.fact_project_finance (month_key date REFERENCES model.dim_date,
    project_key int REFERENCES model.dim_project, category text, amount numeric(12,2), hours numeric(10,2));
CREATE TABLE model.refresh_log (id serial PRIMARY KEY, finished_at timestamptz DEFAULT clock_timestamp(),
    fact_rows int, unmatched_rows int);

CREATE VIEW src.lines AS
    SELECT date_trunc('month', work_date)::date AS month_key, project_code, 'labor' AS category,
           round(hours * cost_rate, 2) AS amount, hours
      FROM src.timesheet WHERE batch_id NOT IN (SELECT batch_id FROM src.excluded_batch)
    UNION ALL
    SELECT date_trunc('month', expense_date)::date, project_code, 'expense', amount, 0 FROM src.expense
    UNION ALL
    SELECT date_trunc('month', invoice_date)::date, project_code, 'revenue', amount, 0 FROM src.invoice
    UNION ALL
    SELECT g.period, g.project_code, g.category, g.amount, 0
      FROM src.general_ledger g JOIN src.included_accrual USING (journal_id);

CREATE VIEW src.resolved_lines AS
    SELECT l.month_key, coalesce(a.project_code, l.project_code) AS project_code, l.project_code AS raw_code,
           l.category, l.amount, l.hours
      FROM src.lines l LEFT JOIN src.code_alias a ON a.raw_code = l.project_code;

CREATE PROCEDURE model.refresh_model() LANGUAGE plpgsql AS $$
BEGIN
    TRUNCATE model.fact_project_finance;

    INSERT INTO model.dim_project (project_code, project_name, practice, project_manager, contract_value,
                                   budget_cost, percent_complete)
    SELECT * FROM src.project ORDER BY project_code
    ON CONFLICT (project_code) DO UPDATE SET contract_value = excluded.contract_value,
        budget_cost = excluded.budget_cost, percent_complete = excluded.percent_complete;

    INSERT INTO model.dim_date
    SELECT DISTINCT month_key, to_char(month_key, 'Mon YYYY'), extract(year FROM month_key),
           extract(month FROM month_key)
      FROM src.resolved_lines
    ON CONFLICT DO NOTHING;

    -- The join drops lines with an unknown project code; refresh_log counts them.
    INSERT INTO model.fact_project_finance
    SELECT l.month_key, p.project_key, l.category, sum(l.amount), sum(l.hours)
      FROM src.resolved_lines l JOIN model.dim_project p USING (project_code)
     GROUP BY l.month_key, p.project_key, l.category;

    INSERT INTO model.refresh_log (fact_rows, unmatched_rows)
    SELECT (SELECT count(*) FROM model.fact_project_finance),
           (SELECT count(*) FROM src.resolved_lines l
             WHERE NOT EXISTS (SELECT 1 FROM model.dim_project p WHERE p.project_code = l.project_code));
END $$;

CREATE VIEW model.reconciliation AS
    WITH report AS (SELECT month_key, category, sum(amount) AS amount FROM model.fact_project_finance GROUP BY 1, 2),
         ledger AS (SELECT period AS month_key, category, sum(amount) AS amount FROM src.general_ledger GROUP BY 1, 2)
    SELECT month_key, category, coalesce(r.amount, 0) AS report_amount, coalesce(l.amount, 0) AS ledger_amount,
           coalesce(r.amount, 0) - coalesce(l.amount, 0) AS difference
      FROM report r FULL JOIN ledger l USING (month_key, category);

CREATE VIEW src.exceptions AS
    WITH batch AS (
        SELECT batch_id, sum(round(hours * cost_rate, 2)) AS amount,
               md5(string_agg(concat_ws('|', project_code, employee, work_date, hours, cost_rate), ';'
                              ORDER BY project_code, employee, work_date, hours)) AS fingerprint
          FROM src.timesheet GROUP BY batch_id)
    SELECT 'duplicate_batch' AS kind, b.batch_id AS ref, b.amount,
           format('Timesheet batch %s repeats batch %s line for line.', b.batch_id, a.batch_id) AS finding,
           NULL::text AS target
      FROM batch a JOIN batch b ON a.fingerprint = b.fingerprint AND a.batch_id < b.batch_id
     WHERE b.batch_id NOT IN (SELECT batch_id FROM src.excluded_batch)
    UNION ALL
    SELECT 'unknown_code', l.project_code, sum(l.amount),
           format('%s expense or time lines use project code %s, which is not in the project list.', count(*), l.project_code),
           (SELECT p.project_code FROM src.project p WHERE p.project_code = translate(l.project_code, 'IO', '10'))
      FROM src.resolved_lines l
     WHERE NOT EXISTS (SELECT 1 FROM src.project p WHERE p.project_code = l.project_code)
     GROUP BY l.project_code
    UNION ALL
    SELECT 'manual_accrual', g.journal_id::text, g.amount,
           format('Manual journal "%s" is in the ledger but in no source system.', g.memo), NULL
      FROM src.general_ledger g
     WHERE g.source = 'manual' AND g.journal_id NOT IN (SELECT journal_id FROM src.included_accrual);

CREATE VIEW model.project_measures WITH (security_invoker = true) AS
    WITH s AS (
        SELECT p.project_code, p.project_name, p.practice, p.project_manager, p.contract_value, p.budget_cost,
               p.percent_complete,
               coalesce(sum(f.amount) FILTER (WHERE f.category = 'revenue'), 0) AS revenue,
               coalesce(sum(f.amount) FILTER (WHERE f.category = 'labor'), 0) AS labor_cost,
               coalesce(sum(f.amount) FILTER (WHERE f.category = 'expense'), 0) AS expense_cost
          FROM model.dim_project p LEFT JOIN model.fact_project_finance f USING (project_key)
         GROUP BY p.project_key)
    SELECT s.*, labor_cost + expense_cost AS total_cost,
           revenue - labor_cost - expense_cost AS margin,
           round((revenue - labor_cost - expense_cost) / nullif(revenue, 0), 4) AS margin_pct,
           round((labor_cost + expense_cost) / nullif(budget_cost, 0), 4) AS budget_used_pct,
           round((labor_cost + expense_cost) / nullif(percent_complete, 0), 2) AS estimate_at_completion,
           contract_value - round((labor_cost + expense_cost) / nullif(percent_complete, 0), 2) AS forecast_margin
      FROM s;

-- Row-level security: superusers bypass it, so report queries run as this role.
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'report_reader') THEN CREATE ROLE report_reader NOLOGIN; END IF;
END $$;
GRANT USAGE ON SCHEMA model TO report_reader;
GRANT SELECT ON model.dim_project, model.dim_date, model.fact_project_finance, model.project_measures TO report_reader;
ALTER TABLE model.dim_project ENABLE ROW LEVEL SECURITY;
ALTER TABLE model.fact_project_finance ENABLE ROW LEVEL SECURITY;
CREATE POLICY by_practice ON model.dim_project FOR SELECT TO report_reader
    USING (current_setting('app.practice', true) IN ('All', practice));
CREATE POLICY by_practice ON model.fact_project_finance FOR SELECT TO report_reader
    USING (project_key IN (SELECT project_key FROM model.dim_project));
