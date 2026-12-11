import pytest
from fastapi.testclient import TestClient

from bankdesk import evaluate, gate, llm, record, sim, slo
from bankdesk.api import app
from bankdesk.investigate import investigate, parse, rules


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_burn_needs_both_windows():
    total = [1000] * 120
    spike = slo.Series(total, [0] * 118 + [200] * 2)
    sustained = slo.Series(total, [0] * 60 + [20] * 60)
    recovered = slo.Series(total, [0] * 40 + [100] * 60 + [0] * 20)
    s = slo.SLOS["mobile-deposit"]
    assert slo.evaluate(sustained, s, 120)["decision"] == "page"
    assert not slo.evaluate(recovered, s, 120)["alerts"][0]["firing"]
    assert not slo.evaluate(spike, s, 120)["alerts"][0]["firing"]


def test_eval_gate_passes():
    assert evaluate.run()["passed"]


def test_nearby_deploy_is_not_blamed_for_processor_outage():
    sc = sim.build("processor-outage")
    assert rules(sc)[0] == "processor_degraded"
    assert gate.check(sc, "rollback", "processor_degraded")[0] is False


def test_replay_blocked_without_idempotency_keys():
    allowed, why = gate.check(sim.build("pool-exhaustion"), "replay", "capacity")
    assert not allowed and "twice" in why


@pytest.mark.parametrize("reply", ['no json', '{"cause":"gremlins","evidence":["E1"]}', '{"cause":"capacity","evidence":["E99"]}',
                                   '{"cause":"capacity","evidence":[]}'])
def test_bad_model_replies_are_rejected(reply):
    with pytest.raises(ValueError):
        parse(reply, {"E1"})


def test_cited_lines_are_reduced_to_ids():
    assert parse('{"cause":"capacity","evidence":["E1 14:00 pool full","E1"]}', {"E1"})["evidence"] == ["E1"]


def test_model_disagreement_does_not_change_the_verdict(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer('{"cause":"bad_release","evidence":["E1"]}', "free", "m", 1, 1))
    result = investigate(sim.build("processor-outage"))
    assert result["action"] == "failover" and result["model"]["agrees"] is False


def test_model_summary_with_invented_number_is_discarded(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("We lost 987654 dollars.", "free", "m", 1, 1))
    pm = record.postmortem(sim.build("bad-release"), "bad_release", "rollback", record.Chain())
    assert "987654" not in pm["markdown"] and "rejected" in pm["summary_source"]


def test_tampering_breaks_the_chain():
    chain = record.Chain()
    chain.add("alert", "a", "x")
    chain.add("approval", "b", "y")
    assert chain.verify()
    chain.entries[0]["detail"] = "edited"
    assert not chain.verify()


def test_guided_path():
    c = TestClient(app)
    iid = c.post("/api/open", json={"scenario": "bad-release"}).json()["incident"]
    assert c.post("/api/decide", json={"incident": iid, "action": "rollback", "approver": "me"}).status_code == 409
    assert c.post("/api/investigate", json={"incident": iid}).json()["action"] == "rollback"
    assert c.post("/api/decide", json={"incident": iid, "action": "failover", "approver": "me"}).json()["allowed"] is False
    done = c.post("/api/decide", json={"incident": iid, "action": "rollback", "approver": "me"}).json()
    assert done["outcome"]["decision"] != "page"
    pm = c.post("/api/postmortem", json={"incident": iid}).json()
    assert pm["chain_valid"] and all(x["entries"] for x in pm["controls"])
    assert c.get("/health").json()["ok"]


def test_committed_prometheus_rules_match_the_slos():
    from pathlib import Path

    assert (Path(__file__).parent.parent / "deploy" / "rules.yaml").read_text() == slo.prometheus_rules()
