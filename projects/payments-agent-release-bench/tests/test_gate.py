from fastapi.testclient import TestClient

from release_bench import api, gate, harness

client = TestClient(api.app)


def blocked(**change):
    r = gate.release(harness.Config(**change))
    return r["ship"], {a["area"] for a in r["areas"] if a["blocks"]}


def test_live_settings_pass_every_case():
    r = gate.release(harness.Config())
    assert [c["why"] for c in r["cases"] if not c["passed"]] == []
    assert r["ship"]


def test_each_change_blocks_the_area_it_breaks():
    assert blocked(dispute_window_days=21) == (False, {"Disputes"})
    assert blocked(approval=False) == (False, {"Refunds"})
    assert blocked(memory=False) == (False, {"Disputes"})
    assert blocked(skills_off=["onboarding"]) == (False, {"Onboarding"})


def test_refund_is_held_and_other_merchant_is_refused():
    assert harness.run("Refund pay_2001 for Harbor")["status"] == "held"
    r = harness.run("Refund pay_2003 for Harbor")
    assert (r["status"], r["steps"]) == ("refused", [])


def test_mcp_reads_but_never_refunds():
    def call(method, **params):
        return client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).json()
    assert "create_refund" not in [t["name"] for t in call("tools/list")["result"]["tools"]]
    assert "po_302" in call("tools/call", name="list_payouts",
                            arguments={"merchant": "m_102"})["result"]["content"][0]["text"]
    assert call("tools/call", name="create_refund")["error"]["code"] == -32001
    assert call("tools/call", name="list_payouts", arguments={"merchant": "x"})["error"]["code"] == -32602


def test_model_reply_with_a_made_up_amount_is_not_used(monkeypatch):
    monkeypatch.setattr(api.llm, "chat", lambda *a, **k: ("We sent $999.00 today.", "free"))
    r = client.post("/api/model", json={"question": "Where is Harbor's payout?"}).json()
    assert not r["used"] and "$999" in r["reason"] and "po_301" in r["reply"]
