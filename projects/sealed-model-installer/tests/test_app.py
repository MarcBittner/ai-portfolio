import pytest
from fastapi.testclient import TestClient

from sealed import ask, evaluate, installer, report
from sealed.api import app
from sealed.environment import EnvError, parse
from sealed.scenarios import SCENARIOS

client = TestClient(app)


def env(name):
    return parse(SCENARIOS[name]["text"])


def installed(name="sealed"):
    e = env(name)
    return report.build(e.partner, installer.install(e, "A. Reviewer", installer.plan_hash(e)))


@pytest.mark.parametrize("name", SCENARIOS)
def test_findings_match_answer_key_and_fixes_hold(name):
    e = env(name)
    assert sorted(f["code"] for f in installer.findings(e)) == sorted(SCENARIOS[name]["expect"])
    assert installer.findings(installer.apply_fixes(e)) == []


def test_install_refused_without_passing_checks_approver_or_matching_plan():
    bad, good = env("vendor-defaults"), env("sealed")
    with pytest.raises(installer.Blocked):
        installer.install(bad, "x", installer.plan_hash(bad))
    with pytest.raises(installer.Blocked):
        installer.install(good, "  ", installer.plan_hash(good))
    with pytest.raises(installer.Blocked):
        installer.install(good, "x", installer.plan_hash(bad))


@pytest.mark.parametrize("name", ["sealed", "own-model-key"])
def test_report_verifies_and_all_claims_hold(name):
    rep = installed(name)
    assert all(c["holds"] for c in rep["body"]["claims"])
    assert report.verify(rep, report.public_key())["valid"]


@pytest.mark.parametrize("how", ["add-connection", "hide-evidence", "resign"])
def test_altered_report_is_rejected(how):
    assert not report.verify(report.tamper(installed(), how), report.public_key())["valid"]


def test_claim_without_evidence_does_not_hold():
    assert not any(c["holds"] for c in report.derive_claims([]))


def test_grounding_rejects_unknown_citation_missing_citation_and_new_number():
    facts = "[E3] Storage encrypted with a key held by the partner."
    assert ask.grounded("Storage is encrypted with a key the partner holds [E3].", facts, ["E3"])
    assert not ask.grounded("The partner holds the key.", facts, ["E3"])
    assert not ask.grounded("The partner holds the key [E9].", facts, ["E3"])
    assert not ask.grounded("The partner holds 2 keys [E3].", facts, ["E3"])
    assert not ask.grounded("Yes, the partner holds the key [E3].", facts, ["E3"])
    assert not ask.grounded("Vendor staff rotate credentials weekly through another broker [E3].", facts, ["E3"])
    access = "[E9] No vendor account, agent or remote session was created."
    assert ask.grounded("No vendor account or remote session was created [E9].", access, ["E9"])
    assert not ask.grounded("A vendor account and remote session was created [E9].", access, ["E9"])


def test_out_of_scope_question_is_declined():
    assert not ask.answer("Are you SOC 2 certified?", installed(), use_model=False)["answered"]


def test_model_reply_without_citation_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(ask, "_gateway", lambda *_: ("Everything is perfectly safe.", "fallback", "small model"))
    out = ask.answer("Who holds the encryption keys?", installed())
    assert out["source"].startswith("template") and "rejected" in out["source"]


@pytest.mark.parametrize("text", ["- a\n- b", "partner: x", ": :", "a: " + "b" * 30_000])
def test_bad_documents_are_refused(text):
    with pytest.raises(EnvError):
        parse(text)


def test_api_walk():
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    first = client.get("/api/scenarios").json()["scenarios"][0]["text"]
    assert not client.post("/api/plan", json={"text": first}).json()["ready"]
    sealed = client.post("/api/seal", json={"text": first}).json()["text"]
    plan = client.post("/api/plan", json={"text": sealed}).json()
    assert plan["ready"]
    rep = client.post("/api/install", json={"text": sealed, "approver": "R", "plan_hash": plan["plan_hash"]}).json()
    assert client.post("/api/verify", json={"report": rep}).json()["valid"]
    assert not client.post("/api/verify", json={"report": rep, "change": "resign"}).json()["valid"]
    assert client.post("/api/ask", json={"report": rep, "question": "Does it send telemetry?"}).json()["answered"]
    assert client.post("/api/ask", json={"report": report.tamper(rep, "resign"), "question": "keys?"}).status_code == 409
    assert client.post("/api/install", json={"text": first, "approver": "R", "plan_hash": "x"}).status_code == 409


def test_eval_gate_passes():
    assert evaluate.run()["passed"]
