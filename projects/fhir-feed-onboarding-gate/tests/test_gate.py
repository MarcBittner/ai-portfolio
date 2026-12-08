from fastapi.testclient import TestClient

from fhirgate import mapping, pipeline
from fhirgate.api import app
from fhirgate.ask import execute, parse_plan
from fhirgate.evalrun import evaluate
from fhirgate.feeds import HARBOR_CSV, N1
from fhirgate.fields import npi_ok
from fhirgate.isolation import seeded, suite
from fhirgate.store import FLAWS

client = TestClient(app)
GOOD = dict(zip(mapping.parse_csv(HARBOR_CSV)[0], [
    "Patient.identifier", "Patient.name.family", "Patient.name.given", "Patient.birthDate", "Patient.gender",
    "Claim.identifier", "Claim.billablePeriod.start", "Claim.provider.npi", "Claim.diagnosis.code",
    "Claim.item.productOrService", "Claim.total", "Claim.payment.amount"], strict=True))


def test_npi_check_digit():
    assert npi_ok("1234567893") and npi_ok(N1)
    assert not npi_ok("1234567890")


def test_model_proposal_is_rejected_when_values_do_not_fit():
    cols, rows = mapping.parse_csv(HARBOR_CSV)
    proposal = {"lname": "Claim.total", "mbr_key": "Patient.identifier"}
    out = {c["column"]: c for c in mapping.resolve(cols, rows, proposal)}
    assert out["lname"]["field"] == "Patient.name.family"
    assert "Claim.total" in out["lname"]["note"]
    assert out["mbr_key"]["source"] == "model"


def test_model_answer_parsing_ignores_unknown_names():
    text = "mbr_key = Patient.identifier\nx=Patient.ssn\n- dob: Patient.birthDate"
    got = mapping.parse_answer(text, ["mbr_key", "dob"])
    assert got == {"mbr_key": "Patient.identifier", "dob": "Patient.birthDate"}


def test_bad_rows_are_quarantined_with_reasons():
    _, rows = mapping.parse_csv(HARBOR_CSV)
    result = pipeline.run(rows, GOOD)
    reasons = {q["claim"]: " ".join(q["reasons"]) for q in result["quarantine"]}
    assert set(reasons) == {"HBC-90004", "HBC-90005", "HBC-90006"}
    assert "check digit" in reasons["HBC-90004"] and "after the service date" in reasons["HBC-90005"]
    assert result["accepted_rows"] == 4


def test_all_attacks_blocked_and_each_flaw_is_caught():
    clean = suite()
    assert clean["blocked"] == clean["total"] == 7
    for flaw in FLAWS:
        assert suite(frozenset({flaw}))["blocked"] < clean["total"], flaw


def test_model_plan_cannot_choose_the_tenant():
    plan = parse_plan('sure {"resource":"Patient","params":{"tenant":"cedar"}}')
    out = execute(seeded().scope("harbor"), plan)
    assert out["refused"] and all(r["id"].startswith("HB-") for r in out["resources"])


def test_gate_blocks_on_leak():
    assert evaluate(flaws=frozenset({"export"}))["gate"] == "BLOCKED"


def test_load_needs_approval_and_required_fields():
    assert client.post("/api/load", json={"csv": HARBOR_CSV, "mapping": GOOD, "approved_by": " "}).status_code == 403
    assert client.post("/api/load", json={"csv": HARBOR_CSV, "mapping": {}, "approved_by": "a"}).status_code == 422
    ok = client.post("/api/load", json={"csv": HARBOR_CSV, "mapping": GOOD, "approved_by": "a"})
    assert ok.status_code == 200 and len(ok.json()["quarantine"]) == 3


def test_routes_work_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.post("/api/map", json={"csv": HARBOR_CSV}).json()["model_note"]
    asked = client.post("/api/ask", json={"tenant": "harbor", "question": "diabetes claims"}).json()
    assert asked["source"] == "keyword rules" and asked["resources"]


def test_data_dictionary_fills_a_loadable_mapping():
    assert client.get("/api/sample").json()["dictionary"] == GOOD
