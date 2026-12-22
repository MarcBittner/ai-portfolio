import copy

from fastapi.testclient import TestClient

from onboarding import ai, plan, rules
from onboarding.api import app

client = TestClient(app)


def sample():
    return client.get("/api/sample").json()


def ids(d):
    return {f["id"] for f in rules.assess(d)}


def test_sample_has_the_planted_problems():
    assert {"upn:praman", "mfa:dokafor", "dup:trading@alderpoint.example", "overlap:azure_vnet", "ike", "eos:DC01",
            "retention", "spf", "mailbox:praman", "everyone:InvestorReporting", "path:DealRoom"} <= ids(sample())
    assert "overlap:aws_vpc" not in ids(sample())


def test_fixing_every_finding_reaches_go():
    d = sample()
    for _ in range(40):
        findings = rules.assess(d)
        if not findings:
            break
        r = client.post("/api/fix", json={"discovery": d, "id": findings[0]["id"]}).json()
        assert findings[0]["id"] not in {f["id"] for f in r["findings"]}
        d = r["discovery"]
    assert rules.assess(d) == []
    assert all(w["status"] == "Ready" for w in plan.waves([]))


def test_waves_after_a_blocked_wave_wait():
    findings = [f for f in rules.assess(sample()) if f["workstream"] == "Network"]
    assert [w["status"] for w in plan.waves(findings)] == ["Ready", "Blocked", "Waiting", "Waiting", "Waiting"]


def test_powershell_quotes_untrusted_names_and_only_previews():
    d = sample()
    d["shares"][1]["name"] = "a'; Remove-Item C:\\ -Recurse; '\nx"
    text = client.post("/api/powershell", json=d).text
    assert "-Name 'a''; Remove-Item C:\\ -Recurse; '' x' " in text
    commands = [line for line in text.splitlines() if line and not line.startswith("#")]
    assert commands and all(line.endswith("-WhatIf") for line in commands)


def test_terraform_uses_the_corrected_range():
    d = rules.fix(sample(), "overlap:azure_vnet")
    assert 'address_space       = ["10.50.0.0/16"]' in client.post("/api/terraform", json=d).text


def test_bad_input_is_refused_with_the_field_named():
    d = sample()
    d["network"]["office"] = "10.0.0.1/16"
    r = client.post("/api/assess", json=d)
    assert r.status_code == 422 and "network.office" in r.json()["detail"]
    d = copy.deepcopy(sample())
    del d["users"][0]["mfa"]
    assert "users[0].mfa" in client.post("/api/assess", json=d).json()["detail"]
    assert client.post("/api/fix", json={"discovery": sample(), "id": "eos:NOPE"}).status_code == 404


def test_model_note_is_checked(monkeypatch):
    findings = rules.assess(sample())
    count = ai.facts(findings)["blockers"]
    good = f"Status: NO-GO. There are {count} blockers to clear before we move."
    assert ai.note(findings, chat=lambda *a: (good, "m"))["text"] == good
    for bad in (f"We are GO with {count} blockers.", f"NO-GO: {count} blockers, done in 14 days.", "NO-GO for now."):
        assert ai.note(findings, chat=lambda *a, bad=bad: (bad, "m"))["source"].startswith("Standard template")
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert ai.note(findings)["checked"] == "Model unavailable"


def test_record_lists_every_server():
    text = client.post("/api/record", json=sample()).text
    assert all(s["name"] in text for s in sample()["servers"])
