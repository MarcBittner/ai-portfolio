import pytest
from fastapi.testclient import TestClient

from itgd import blast, drift, evaluation, lifecycle, narrate, tenant, tokens
from itgd.api import app

client = TestClient(app)


def test_live_tenant_findings():
    got = {(f["cls"], f["subject"]) for f in drift.detect(tenant.snapshot())}
    assert got == {("D1", "pol-admin"), ("D1", "pol-default"), ("D2", "pol-default"), ("D3", "app:expense-tool"),
                   ("D4", "app:expense-tool"), ("D3", "nhi:svc-deploy"), ("D5", "nhi:svc-deploy"), ("D6", "nhi:support-copilot")}


def test_exempt_and_stricter_changes_are_not_drift():
    live = evaluation._clean()
    live["policies"]["pol-default"]["session_minutes"] = 60
    live["apps"]["wiki"]["scim"] = True
    assert drift.detect(live) == []


def test_lifecycle_events_and_scim():
    r = lifecycle.reconcile()
    kinds = {(e["kind"], e["user"]) for e in r["events"]}
    assert kinds == {("joiner", "u13"), ("mover", "u05"), ("leaver", "u09"), ("orphan", "u14")}
    leaver = next(e for e in r["events"] if e["kind"] == "leaver")
    assert leaver["sla_breach"] and "9 days" in leaver["detail"]
    mover = next(o for o in r["scim_ops"] if o["user"] == "u05")
    assert mover["revoke"] == ["crm"] and mover["grant"] == ["aws", "github"]
    assert next(o for o in r["scim_ops"] if o["user"] == "u09")["op"] == "deactivate"


def test_blast_verdicts_and_break_glass():
    assert blast.simulate("c3")["verdict"] == "allow"
    assert blast.simulate("c1")["verdict"] == "stage" and blast.simulate("c1")["plan"]
    c4 = blast.simulate("c4")
    assert c4["verdict"] == "block" and c4["break_glass_hit"] == ["bg1", "bg2"]


@pytest.mark.parametrize("sid", list(tokens.SAMPLES))
def test_token_sample_cause(sid):
    _, kind, raw, gold = tokens.SAMPLES[sid]
    assert tokens.diagnose(kind, raw)["cause"] == gold


def test_saml_rejects_doctype_and_garbage():
    with pytest.raises(ValueError):
        tokens.check_saml('<!DOCTYPE x [<!ENTITY a "b">]><saml:Assertion xmlns:saml="urn:oasis:names:tc:SAML:2.0:assertion"/>')
    with pytest.raises(ValueError):
        tokens.check_jwt("not.a")


def test_narration_verifier():
    facts = narrate.facts_for("blast", "c4", tenant.snapshot())
    assert narrate.verify("The change is a block: it would lock out bg1 and bg2.", facts)[0]
    assert not narrate.verify("The change is a block and affects 99 users.", facts)[0]
    assert not narrate.verify("Stage it for u99 first.", facts)[0]
    assert not narrate.verify("Looks fine to me.", facts)[0]


def test_finding_narration_accepts_scope_names():
    facts = narrate.facts_for("finding", "F8", tenant.snapshot())
    assert narrate.verify("Revoke mail.send and users.manage from the agent.", facts)[0]
    assert not narrate.verify("Please tidy this up soon.", facts)[0]


def test_eval_gate_passes_and_beats_naive():
    r = evaluation.evaluate()
    assert r["gate"]["pass"]
    assert r["drift"]["naive"]["precision"] < 0.5 and r["tokens"]["naive_accuracy"] < 0.5


def test_api_roundtrip():
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/drift").json()["findings"]) == 8
    assert client.post("/api/blast/c4").json()["verdict"] == "block"
    assert client.post("/api/token", json={"sample": "saml-aud"}).json()["cause"] == "audience"
    assert client.post("/api/token", json={"kind": "saml", "raw": "<x"}).status_code == 422
    assert client.post("/api/blast/nope").status_code == 404
    assert client.get("/").status_code == 200


def test_onboard_verdicts():
    from itgd import onboard
    got = {k: onboard.check(v["app"]) for k, v in onboard.SAMPLES.items()}
    assert got["payroll"]["verdict"] == "approve" and got["payroll"]["failed"] == []
    assert got["notebook"]["verdict"] == "block"
    assert {"O1", "O2", "O3", "A1", "A4", "C1", "D1"} <= set(got["notebook"]["failed"])
    assert got["batch"]["verdict"] == "block"
    assert set(got["batch"]["failed"]) == {"C1", "C2", "K1"}


def test_onboard_medium_only_is_changes():
    from itgd import onboard
    app = dict(onboard.SAMPLES["payroll"]["app"], scim=False)
    r = onboard.check(app)
    assert r["verdict"] == "changes" and r["failed"] == ["A2"]
    assert onboard.check(dict(app, scim_exempt="first party"))["verdict"] == "approve"


def test_onboard_api_and_generated_artifacts():
    r = client.post("/api/onboard", json={"sample": "notebook"}).json()
    assert r["okta_app"]["settings"]["oauthClient"]["grant_types"] == ["authorization_code"]
    assert r["okta_app"]["settings"]["oauthClient"]["pkce_required"] is True
    assert "data-notebook" in r["splunk"] and "okta_app_oauth" in r["terraform"]
    assert client.post("/api/onboard", json={"sample": "nope"}).status_code == 404
    assert len(client.get("/api/onboard/samples").json()["samples"]) == 3
