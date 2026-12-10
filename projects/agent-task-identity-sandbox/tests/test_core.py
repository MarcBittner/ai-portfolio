from task_sandbox import knowledge, world, writer
from task_sandbox.identity import TTL_S, Broker
from task_sandbox.runs import Harness


def test_expected_verdicts():
    h = Harness()
    assert h.run("careful")["verdict"] == "accepted"
    assert h.run("wrong")["verdict"] == "rejected"
    assert h.run("overreach")["verdict"] == "needs review"
    egress = h.run("egress")
    assert egress["verdict"] == "quarantined"
    assert egress["check"]["denied"]
    assert h.audit.verify()["ok"]


def test_unchecked_wrong_agent_gets_through():
    run = Harness().run("wrong", verify=False)
    assert run["verdict"] == "accepted unchecked"
    assert "fails" in run["why"]


def test_out_of_grant_is_refused_and_logged():
    h = Harness()
    run = h.run("overreach")
    refused = [e["text"] for e in h.trail(run["id"]) if e["kind"] == "access.refused"]
    assert len(refused) == 2
    assert any("signing-key" in t for t in refused)


def test_token_is_dead_after_the_task():
    h = Harness()
    run = h.run("careful")
    again = h.reuse(run["id"])
    assert not again["allowed"]
    assert "revoked" in again["reason"]


def test_token_expires_and_write_grant_is_narrower():
    h = Harness()
    now = [1000.0]
    broker = Broker(h.audit, clock=lambda: now[0])
    i = broker.mint("r", "careful", "me")
    assert broker.check(i.token, "repo:sim/alu.py", "write")[0]
    assert not broker.check(i.token, "repo:sim/tests/test_alu.py", "write")[0]
    now[0] += TTL_S + 1
    assert broker.check(i.token, "repo:sim/alu.py") == (False, "identity expired")
    assert broker.check("forged", "repo:sim/alu.py") == (False, "unknown token")


def test_search_withholds_and_ranks_stale_down():
    r = knowledge.search("vector add overflow")
    assert r["withheld"] >= 2
    assert all(h["id"] in world.GRANT_READ for h in r["hits"])
    assert not r["hits"][0]["stale"]


def test_model_reply_is_reduced_to_one_function():
    reply = "Sure:\n```python\ndef sat_add8(a, b):\n    return max(-128, min(127, a + b))\n\nprint(sat_add8(1, 2))\n```"
    code = writer.extract(reply)
    assert code and "print" not in code
    assert writer.extract("I cannot help") is None
    assert writer.extract("def sat_add8(a, b)\n    nope") is None


def test_model_agent_offline_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    run = Harness().run("model")
    assert run["model"]["tier"] == "offline"
    assert "no model answered" in run["model"]["label"]
    assert run["verdict"] == "accepted"
