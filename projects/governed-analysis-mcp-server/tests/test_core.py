import pytest

from analysis_mcp import data, stats, tools
from analysis_mcp.auth import DEMO_TOKENS
from analysis_mcp.sqlguard import SqlRefused, run_select

ANALYST, STEWARD, VIEWER = (DEMO_TOKENS[k] for k in ("demo-analyst", "demo-steward", "demo-viewer"))


@pytest.mark.parametrize("sql", [
    "DROP TABLE orders", "SELECT 1; SELECT 2", "PRAGMA table_info(orders)",
    "WITH x AS (SELECT 1) INSERT INTO orders SELECT * FROM orders", "UPDATE orders SET amount = 0", ""])
def test_guard_refuses(sql):
    with pytest.raises(SqlRefused):
        run_select(data.CONN_RAW, sql)


def test_guard_runs_select_and_caps_rows():
    out = run_select(data.CONN_RAW, "SELECT visit_id FROM clinic_visits")
    assert out["row_count"] == 50 and out["truncated"]


def test_guard_stops_runaway_query():
    with pytest.raises(SqlRefused):
        run_select(data.CONN_RAW, "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM r) SELECT COUNT(*) FROM r")


def test_pii_masked_unless_scope():
    masked = tools.call(ANALYST, "run_sql", {"sql": "SELECT email FROM clinic_visits LIMIT 3"})
    raw = tools.call(STEWARD, "run_sql", {"sql": "SELECT email FROM clinic_visits LIMIT 3"})
    assert all(r[0].startswith("masked-") for r in masked["rows"]) and masked["masked"]
    assert all("@" in r[0] for r in raw["rows"]) and not raw["masked"]


def test_masking_is_stable_and_row_counts_match():
    a = tools.call(ANALYST, "run_sql", {"sql": "SELECT COUNT(DISTINCT email) FROM clinic_visits"})
    b = tools.call(STEWARD, "run_sql", {"sql": "SELECT COUNT(DISTINCT email) FROM clinic_visits"})
    assert a["rows"] == b["rows"]


def test_compare_groups_matches_hand_computation():
    r = tools.call(ANALYST, "compare_groups", {"dataset": "clinic_visits", "metric": "systolic_bp",
                                               "group_col": "arm", "a": "treated", "b": "control"})
    t = [x[7] for x in data.RAW["clinic_visits"] if x[5] == "treated"]
    c = [x[7] for x in data.RAW["clinic_visits"] if x[5] == "control"]
    assert r["diff"] == round(stats.mean(t) - stats.mean(c), 2) and r["diff"] < 0 and r["p_value"] < 0.01


@pytest.mark.parametrize("args", [
    {"dataset": "nope", "metric": "age", "group_col": "arm", "a": "x", "b": "y"},
    {"dataset": "clinic_visits", "metric": "email", "group_col": "arm", "a": "treated", "b": "control"},
    {"dataset": "clinic_visits", "metric": "age", "group_col": "arm; DROP", "a": "x", "b": "y"},
    {"dataset": "clinic_visits", "metric": "age", "group_col": "arm", "a": "none", "b": "control"}])
def test_compare_groups_rejects_bad_args(args):
    with pytest.raises(tools.ToolError):
        tools.call(ANALYST, "compare_groups", args)


def test_fit_trend_known_line():
    assert stats.ols([1, 2, 3, 4], [3, 5, 7, 9]) == {"n": 4, "slope": 2.0, "intercept": 1.0, "r2": 1.0}


def test_publish_blocks_personal_data():
    with pytest.raises(tools.ToolError) as e:
        tools.call(STEWARD, "publish_report", {"title": "x", "body": "ping ada.alder1@example.org"})
    assert e.value.kind == "pii"
    assert tools.call(STEWARD, "publish_report", {"title": "ok", "body": "mean bp fell"})["published"]


def test_viewer_lacks_publish_scope(svc):
    with pytest.raises(tools.ToolError) as e:
        svc.call(VIEWER, "publish_report", {"title": "a", "body": "b"})
    assert e.value.kind == "scope"
    assert svc.audit.rows(1)[0]["outcome"] == "denied"
