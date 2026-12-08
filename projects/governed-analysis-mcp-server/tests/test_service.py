from analysis_mcp import mcp
from analysis_mcp.auth import DEMO_TOKENS

ANALYST = DEMO_TOKENS["demo-analyst"]


def test_audit_chain_append_only_and_replay(svc):
    res = svc.call(ANALYST, "run_sql", {"sql": "SELECT region, COUNT(*) FROM orders GROUP BY region"})
    rep = svc.replay(res["run"]["seq"])
    assert rep["identical"] and rep["recorded_hash"] == res["run"]["result_hash"]
    assert svc.audit.verify()["ok"]
    assert "append-only" in svc.audit.raw_rewrite(res["run"]["seq"], "{}")


def test_replay_refuses_side_effects_and_unknown(svc):
    pub = svc.call(DEMO_TOKENS["demo-steward"], "publish_report", {"title": "t1", "body": "b1"})
    assert not svc.replay(pub["run"]["seq"])["ok"]
    assert not svc.replay(10**9)["ok"]


def test_replay_detects_changed_data(svc, monkeypatch):
    res = svc.call(ANALYST, "run_sql", {"sql": "SELECT COUNT(*) FROM orders"})
    from analysis_mcp import data
    data.CONN_MASKED.execute("INSERT INTO orders VALUES (9999, 'x', 'north', 'web', 1, 1.0)")
    try:
        assert svc.replay(res["run"]["seq"])["identical"] is False
    finally:
        data.CONN_MASKED.execute("DELETE FROM orders WHERE order_id = 9999")


def test_mcp_protocol(svc):
    init = mcp.handle(svc, None, {"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init["result"]["serverInfo"]["name"] == "governed-analysis-mcp-server"
    assert mcp.handle(svc, None, {"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert mcp.handle(svc, None, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})["error"]["code"] == -32001
    names = {t["name"] for t in mcp.handle(
        svc, DEMO_TOKENS["demo-viewer"], {"jsonrpc": "2.0", "id": 3, "method": "tools/list"})["result"]["tools"]}
    assert "run_sql" in names and "publish_report" not in names
    assert mcp.handle(svc, ANALYST, {"jsonrpc": "2.0", "id": 4, "method": "nope"})["error"]["code"] == -32601
    assert mcp.handle(svc, ANALYST, [1])["error"]["code"] == -32600
