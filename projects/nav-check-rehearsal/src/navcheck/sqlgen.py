"""Writes the SQL of a check. It keeps to functions that DuckDB and Spark SQL share."""
from .config import Config, tidy


def build_sql(c: Config) -> str:
    paid = "distribution" if c.distributions == "add_back" else "0"
    by_class = "".join(f"\n        WHEN '{name}' THEN CAST({tidy(v)} AS DOUBLE)"
                       for name, v in sorted(c.tolerance_bps.by_asset_class.items()))
    default = f"CAST({tidy(c.tolerance_bps.default)} AS DOUBLE)"
    tolerance = f"CASE asset_class{by_class}\n        ELSE {default} END" if by_class else default
    n = c.unchanged_nav_days
    lags = "".join(f",\n    LAG(nav_per_share, {i}) OVER (PARTITION BY fund ORDER BY nav_date) AS nav_{i}_back"
                   for i in range(1, n + 1))
    repeated = " AND ".join(f"nav_per_share = nav_{i}_back" for i in range(1, n + 1))
    repeated_result = f"\n    WHEN {repeated} THEN 'exception'" if n else ""
    repeated_reason = f"\n    WHEN {repeated} THEN 'nav repeated'" if n else ""
    missing = "not tested" if c.when_input_missing == "not_tested" else "pass"
    return f"""WITH fund_list AS (
  SELECT fund, MAX(asset_class) AS asset_class, MIN(nav_date) AS first_date
  FROM nav_file GROUP BY fund
),
calendar AS (
  SELECT DISTINCT nav_date FROM nav_file
),
-- One row per fund and day, also when a file has no row for it.
fund_day AS (
  SELECT c.nav_date, f.fund, f.asset_class, n.nav_per_share, b.benchmark_level,
    COALESCE(d.amount_per_share, 0) AS distribution,
    COALESCE(e.corrected_nav, n.nav_per_share) AS final_nav
  FROM fund_list f
  JOIN calendar c ON c.nav_date >= f.first_date
  LEFT JOIN nav_file n ON n.fund = f.fund AND n.nav_date = c.nav_date
  LEFT JOIN benchmark_file b ON b.fund = f.fund AND b.nav_date = c.nav_date
  LEFT JOIN distribution_file d ON d.fund = f.fund AND d.ex_date = c.nav_date
  LEFT JOIN error_log e ON e.fund = f.fund AND e.nav_date = c.nav_date
),
with_prior AS (
  SELECT *,
    LAG(nav_date) OVER (PARTITION BY fund ORDER BY nav_date) AS prior_date,
    LAG(final_nav) OVER (PARTITION BY fund ORDER BY nav_date) AS prior_nav,
    LAG(benchmark_level) OVER (PARTITION BY fund ORDER BY nav_date) AS prior_level{lags}
  FROM fund_day
),
moves AS (
  SELECT *,
    ROUND(((nav_per_share + {paid}) / prior_nav - 1) * 10000, 4) AS fund_move_bps,
    ROUND((benchmark_level / prior_level - 1) * 10000, 4) AS benchmark_move_bps,
    ROUND(((nav_per_share + {paid}) / prior_nav - benchmark_level / prior_level) * 10000, 4) AS difference_bps,
    {tolerance} AS tolerance_bps
  FROM with_prior
)
SELECT nav_date, fund, asset_class, nav_per_share, prior_nav, distribution, benchmark_level, prior_level,
  fund_move_bps, benchmark_move_bps, difference_bps, tolerance_bps,
  CASE
    WHEN prior_date IS NULL THEN 'first day'{repeated_result}
    WHEN difference_bps IS NULL THEN '{missing}'
    WHEN ABS(difference_bps) > tolerance_bps THEN 'exception'
    ELSE 'pass'
  END AS result,
  CASE
    WHEN prior_date IS NULL THEN 'no prior day'{repeated_reason}
    WHEN difference_bps IS NULL THEN 'input missing'
    WHEN ABS(difference_bps) > tolerance_bps THEN 'over tolerance'
    ELSE 'within tolerance'
  END AS reason
FROM moves
ORDER BY fund, nav_date
"""
