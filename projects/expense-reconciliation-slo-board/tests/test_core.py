import pytest
from fastapi.testclient import TestClient

from reconboard import evaluate, gate, llm, recon, record, sim, slo
from reconboard.api import app
from reconboard.investigate import investigate, parse, rules


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_burn_needs_both_windows():
    total = [1000] * 120
    spike = slo.Series(total, [0] * 118 + [200] * 2)
    sustained = slo.Series(total, [0] * 60 + [20] * 60)
    recovered = slo.Series(total, [0] * 40 + [100] * 60 + [0] * 20)
    s = slo.SLOS["spend-controls"]
    assert slo.evaluate(sustained, s, 120)["decision"] == "page"
    assert not slo.evaluate(recovered, s, 120)["alerts"][0]["firing"]
    assert not slo.evaluate(spike, s, 120)["alerts"][0]["firing"]


def test_eval_gate_passes():
    assert evaluate.run()["passed"]


def test_stalled_matcher_pages_while_authorization_stays_quiet():
    sc = sim.build("matcher-stalled")
    board = {n: slo.evaluate(sc.series[n], s, sim.NOW)["decision"] for n, s in slo.SLOS.items()}
    assert board["reconciliation"] == "page" and board["card-authorization"] == "quiet"
    assert rules(sc)[0] == "matcher_stalled"
    assert recon.check(*recon.sample(sc))["by_kind"]["not in ledger"] > 0
    assert gate.execute(sc, "restart_matcher")["reconciliation"]["exceptions"] == 0


def test_reconciliation_names_each_kind_of_exception():
    txns = [{"id": i, "minute": sim.NOW - 30, "cents": 100, "merchant": "m"} for i in "abcd"]
    txns.append({"id": "new", "minute": sim.NOW - 1, "cents": 100, "merchant": "m"})
    ledger = [{"txn_id": "a", "cents": 100}, {"txn_id": "b", "cents": 90}, {"txn_id": "c", "cents": 100}, {"txn_id": "c", "cents": 100}]
    r = recon.check(txns, ledger)
    assert (r["matched"], r["waiting"]) == (1, 1)
    assert r["by_kind"] == {"not in ledger": 1, "amount differs": 1, "posted twice": 1}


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


def test_terraform_objectives_match_the_slos():
    import re
    from pathlib import Path

    tf = (Path(__file__).parent.parent / "deploy" / "terraform" / "main.tf").read_text()
    found = {k: float(v) for k, v in re.findall(r'^\s+"([a-z-]+)"\s+= (0\.\d+)$', tf, re.M)}
    assert found == {n: s.objective for n, s in slo.SLOS.items()}
