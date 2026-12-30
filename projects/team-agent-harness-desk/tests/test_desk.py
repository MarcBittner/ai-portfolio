import json

from fastapi.testclient import TestClient

from harnessdesk.api import app

c = TestClient(app)


def post(sid, path, body):
    return c.post(path, json=body, headers={"x-session": sid}).json()


def ask(sid, team, q):
    return post(sid, "/api/ask", {"team": team, "question": q})


def test_settlement_match_finds_the_planted_exceptions():
    out = ask("match-0001", "finance", "which payments did not settle at the bank?")
    assert {(r["payment"], r["finding"]) for r in out["rows"]} == {
        ("PAY-1006", "no bank line"), ("PAY-1024", "short at the bank"),
        ("PAY-1052", "short at the bank"), ("PAY-1071", "paid twice")}
    assert out["headline"].startswith("116 of 120 payments match.")


def test_team_rule_changes_the_result():
    post("rule-0001", "/api/rule", {"team": "finance", "value": 5})
    out = ask("rule-0001", "finance", "match the bank file")
    assert "PAY-1052" not in {r["payment"] for r in out["rows"]}


def test_another_teams_tool_is_refused():
    out = ask("scope-0001", "finance", "what partner fees do we owe?")
    assert "belongs to Partnerships" in out["refused"] and "rows" not in out


def test_stale_data_gives_no_answer_and_no_approval():
    out = ask("stale-0001", "finance", "match the bank file")
    post("stale-0001", "/api/data", {"broken": True})
    assert "failed" in ask("stale-0001", "finance", "match the bank file")["refused"]
    d = post("stale-0001", "/api/decide", {"team": "finance", "proposal": out["rows"][0]["proposal"], "approve": True})
    assert d["refused"].startswith("Cannot approve")


def test_only_the_owning_team_approves_once():
    pid = ask("appr-0001", "compliance", "what is held for review?")["rows"][0]["proposal"]
    assert "Only Compliance" in post("appr-0001", "/api/decide", {"team": "finance", "proposal": pid, "approve": True})["refused"]
    body = {"team": "compliance", "proposal": pid, "approve": True}
    assert post("appr-0001", "/api/decide", body)["proposal"]["state"] == "approved"
    assert "Already" in post("appr-0001", "/api/decide", body)["refused"]


def test_watch_list_catches_a_respelled_name():
    out = ask("watch-0001", "compliance", "review holds")
    assert {r["payment"] for r in out["rows"]} == {"PAY-1012", "PAY-1038", "PAY-1065"}


def test_mcp_lists_and_runs_only_the_teams_tools_and_cannot_approve():
    def rpc(method, params=None):
        return post("mcp-00001", "/mcp/finance", {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})

    assert [t["name"] for t in rpc("tools/list")["result"]["tools"]] == ["match_settlement"]
    assert rpc("tools/call", {"name": "review_queue"})["result"]["isError"]
    assert "approve" not in json.dumps(rpc("tools/list"))
    assert rpc("approve")["error"]["code"] == -32601
    assert rpc("tools/call", {"name": "match_settlement"})["result"]["structuredContent"]["rows"]


def test_bad_session_is_named():
    r = c.get("/api/state", headers={"x-session": "!"})
    assert r.status_code == 400 and "x-session" in r.json()["detail"]
