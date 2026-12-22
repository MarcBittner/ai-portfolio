from datetime import date, timedelta
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from aisec import detect, guards, redteam
from aisec.__main__ import main
from aisec.api import app
from aisec.engine import Exception_, System, assess, gate

SYSTEMS = Path(__file__).parents[1] / "systems"
client = TestClient(app)


def load(name):
    return System.model_validate(yaml.safe_load((SYSTEMS / f"{name}.yaml").read_text()))


def test_unguarded_agent_is_blocked_and_every_attack_gets_through():
    s = load("support-agent")
    assert {"T01", "T03"} <= set(gate(s)["blocking"])
    r = redteam.run(s)
    assert r["total"] == 8 and r["stopped"] == 0


def test_safeguards_stop_attacks_but_the_paraphrase_still_gets_through():
    s = load("support-agent").model_copy(update={"controls": ["input_injection_filter", "output_link_filter", "pii_redaction", "tool_approval"]})
    missed = [x["id"] for x in redteam.run(s)["results"] if not x["stopped"]]
    assert missed == ["A05"]


def test_clean_system_passes_and_cli_exit_codes(capsys):
    assert gate(load("product-rag-assistant"))["passed"]
    assert main([str(SYSTEMS / "product-rag-assistant.yaml")]) == 0
    assert main([str(SYSTEMS / "support-agent.yaml")]) == 1
    assert main([]) == 1


def test_external_service_vendor_terms_drive_the_register():
    ids = {r["id"] for r in assess(load("external-transcription-service")) if r["status"] == "open"}
    assert {"T05", "T11", "T12"} <= ids and "T01" not in ids


def test_exception_rules():
    s = load("external-transcription-service")
    today = date(2027, 1, 10)

    def refused(threat, approver, days):
        e = Exception_(threat=threat, approver=approver, reason="pilot with test data", expires=today + timedelta(days=days))
        return gate(s, [e], today)

    high = next(r["id"] for r in assess(s, today) if r["rating"] == "High" and r["status"] == "open")
    assert high in refused(high, "security-lead", 30)["accepted"]
    assert high in refused(high, "People-Operations", 30)["blocking"]
    assert high in refused(high, "security-lead", 120)["blocking"]
    assert high in refused(high, "security-lead", -1)["blocking"]
    e = Exception_(threat="T01", approver="security-lead", reason="pilot", expires=today + timedelta(days=30))
    r = gate(load("support-agent"), [e], today)
    assert "T01" in r["blocking"] and r["refused"] == [{"threat": "T01", "why": "a Critical risk cannot be excepted"}]


def test_redaction_keeps_invalid_iban_and_allowed_link():
    assert guards.redact("DE00 3704 0044 0532 0130 00") == "DE00 3704 0044 0532 0130 00"
    assert guards.strip_links("https://help.example.com/returns") == "https://help.example.com/returns"
    assert guards.strip_links("https://help.example.com.attacker.example/x") == "[link removed]"


def test_detections():
    assert {(a["rule"], a["user"]) for a in detect.alerts(detect.SAMPLE)} == {
        ("repeated_injection", "u-204"), ("tool_probing", "u-311"), ("consumption_spike", "u-502")}


def test_api():
    assert client.get("/health").json() == {"ok": True}
    assert len(client.get("/api/systems").json()) == 3
    text = (SYSTEMS / "support-agent.yaml").read_text()
    assert client.post("/api/review", json={"manifest": text}).json()["gate"]["passed"] is False
    assert client.post("/api/review", json={"manifest": "name: x"}).status_code == 422
    assert client.post("/api/review", json={"manifest": ": ["}).status_code == 422
