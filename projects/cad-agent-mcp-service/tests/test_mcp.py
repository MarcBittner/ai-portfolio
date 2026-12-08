import json

from conftest import AGENT, VIEWER


def rpc(client, method, params=None, headers=AGENT, mid=1):
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": mid, "method": method,
                                  "params": params or {}}, headers=headers)
    return r.status_code, r.json() if r.content and r.status_code != 202 else None


def call(client, tool, args, headers=AGENT):
    _, body = rpc(client, "tools/call", {"name": tool, "arguments": args}, headers)
    return json.loads(body["result"]["content"][0]["text"]), body["result"]["isError"]


def test_initialize_needs_no_token_but_tools_do(client):
    _, body = rpc(client, "initialize", headers={})
    assert body["result"]["serverInfo"]["name"] == "cad-agent-mcp-service"
    _, body = rpc(client, "tools/list", headers={})
    assert body["error"]["code"] == -32001


def test_tools_list_has_schemas(client):
    _, body = rpc(client, "tools/list")
    names = {t["name"] for t in body["result"]["tools"]}
    assert {"create_part", "add_hole", "run_cad_script", "check_dfm"} <= names
    assert all(t["inputSchema"]["additionalProperties"] is False for t in body["result"]["tools"])


def test_notification_gets_202(client):
    r = client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                    headers=AGENT)
    assert r.status_code == 202


def test_create_drill_check_roundtrip(client):
    made, err = call(client, "create_part", {"name": "t", "shape": "box", "length": 50,
                                             "width": 30, "thickness": 5})
    assert not err
    pid = made["part_id"]
    call(client, "add_hole", {"part_id": pid, "x": 25, "y": 15, "dia": 6})
    dfm, _ = call(client, "check_dfm", {"part_id": pid})
    assert dfm["pass"] is True


def test_viewer_cannot_write_and_it_is_audited(client, svc):
    res, err = call(client, "create_part", {"name": "x", "shape": "box", "length": 5,
                                            "width": 5, "thickness": 5}, VIEWER)
    assert err and res["control"] == "permission"
    last = svc.audit.rows(1)[0]
    assert last["outcome"] == "denied" and last["actor"] == "viewer"


def test_bad_arguments_rejected(client):
    for args in ({"name": "x", "shape": "box", "length": "5", "width": 5, "thickness": 5},
                 {"name": "x", "shape": "box", "length": 5, "width": 5, "thickness": 5,
                  "extra": 1},
                 {"name": "x", "shape": "sphere", "thickness": 5}):
        res, err = call(client, "create_part", args)
        assert err and res["control"] == "bad-arguments"


def test_script_via_mcp_runs_in_sandbox(client):
    res, err = call(client, "run_cad_script", {"code": "part = cad.box(20, 20, 5)\n"})
    assert not err and res["status"] == "ok" and res["part_id"]
