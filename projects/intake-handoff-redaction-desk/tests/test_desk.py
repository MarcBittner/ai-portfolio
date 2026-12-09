from fastapi.testclient import TestClient

from handoff_desk import api, clinical, data, evals, pipeline, redact, scheduler, ticket

client = TestClient(api.app)
NOTES = {s["id"]: s["note"] for s in data.SAMPLES}


def test_model_prompt_has_no_identifiers_or_clinical_text(monkeypatch):
    seen = []
    monkeypatch.setattr(pipeline.llm, "chat", lambda system, prompt, **kw: seen.append(prompt))
    pipeline.run(NOTES["routine"], use_model=True)
    for secret in ("Maya", "Okafor", "555-0142", "maya.okafor", "W123456789", "04/12/1991", "Alder", "94610", "Lewis", "panic", "sleeping"):
        assert secret not in seen[0]
    assert "[NAME_" in seen[0]


def test_crisis_blocks_without_model_call(monkeypatch):
    monkeypatch.setattr(pipeline.llm, "chat", lambda *a, **k: (_ for _ in ()).throw(AssertionError("called")))
    r = client.post("/api/run", json={"note": NOTES["crisis"]}).json()
    assert r["crisis"] and r["blocked"]
    assert client.post("/api/approve", json={"run_id": r["run_id"]}).status_code == 409


def test_model_values_outside_the_schema_are_rejected():
    fallback = ticket.rules("therapy, Aetna")
    out, rejected = ticket.parse('{"service":"therapy","payer":"Maya has depression","modality":"video","times":["evenings"],"actions":["delete_all"]}', fallback)
    assert out["payer"] == "Aetna" and set(rejected) == {"payer", "actions"}


def test_gate_catches_identifier_and_clinical_text():
    note = NOTES["routine"]
    assert ticket.gate(note, "call Maya about panic attacks")
    assert not ticket.gate(note, '{"service": "therapy"}')


def test_retry_does_not_duplicate():
    s = scheduler.FlakyScheduler()
    first = scheduler.send(s, "k", {"a": 1})
    assert first["ok"] and len(first["log"]) == 3 and len(s.records) == 1
    assert scheduler.send(s, "k", {"a": 1})["record"] == first["record"] and len(s.records) == 1


def test_repeated_name_shares_one_token():
    masked, _ = redact.mask("Patient: Maya Okafor. Maya prefers video.")
    assert "Maya" not in masked
    assert clinical.split("Wants video. Has anxiety.")[1] == ["Has anxiety."]


def test_eval_gate_passes_and_hard_set_reports_misses():
    r = evals.report()
    assert r["gate"] == "pass", r["failures"]
    assert r["hard"]["misses"] and r["hard"]["clinical_leaks"]


def test_guided_flow_over_http():
    r = client.post("/api/run", json={"note": NOTES["routine"], "use_model": False}).json()
    assert not r["blocked"] and r["ticket"]["payer"] == "Aetna" and r["ticket"]["times"] == ["evenings", "weekends"]
    assert "request_referral_form" in r["ticket"]["actions"]
    assert client.post("/api/approve", json={"run_id": r["run_id"]}).json()["ok"]
    assert client.get("/api/usage").json()["live"]["sent"] >= 1
    assert client.get("/health").status_code == 200 and "Intake handoff desk" in client.get("/").text


def test_code_overrides_model_actions_it_can_check():
    out, changed = ticket.enforce({"actions": ["collect_member_id", "call_back"]}, "id [MEMBER_ID_1]")
    assert changed and out["actions"] == ["call_back", "schedule_first_visit"]
