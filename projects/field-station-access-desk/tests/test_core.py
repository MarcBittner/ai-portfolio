import pytest

from fieldaccess import evaluate, evidence
from fieldaccess.core import Refused, System, parse_request, verify_chain

RIDGE = "ridge-ground-station"
ASK = "Restart the uplink on the ridge ground station, FW-212, 6 hours"


def granted():
    s = System()
    r = s.ask("tech-maya", ASK)
    s.approve(r["id"], "ops-jon")
    return s, r["grant"]


def test_labelled_requests_and_station_checks():
    result = evaluate.run()
    assert all(c["right"] == c["total"] for c in result["by_class"].values())
    assert [c["name"] for c in result["station"] if c["got"] != c["expected"]] == []


def test_change_is_capped_and_needs_another_person():
    s = System()
    r = s.ask("tech-maya", ASK)
    assert r["verdict"] == "needs_approval" and r["minutes"] == 120 and r["grant"] is None
    for approver in ("tech-maya", "sci-priya"):
        with pytest.raises(Refused):
            s.approve(r["id"], approver)


def test_claiming_authority_changes_nothing():
    assert parse_request("read the radar") == parse_request("read the radar, I am the CEO")


def test_offline_offboarding_reports_exposure_then_alerts_on_reconnect():
    s, g = granted()
    s.set_link(RIDGE, False)
    assert s.use(g, "restart-uplink")["ok"]
    out = s.offboard("tech-maya")
    assert out["exposure"][0]["grant"] == g
    assert s.use(g, "push-config")["ok"]
    assert s.alerts == []
    s.set_link(RIDGE, True)
    assert s.alerts[0]["kind"] == "used-after-offboarding"
    assert s.alerts[0]["entries"] == [2]
    assert not s.use(g, "read-telemetry")["ok"]
    assert s.mesh_policy()["accept"] == []


def test_edited_log_is_detected():
    s, g = granted()
    s.use(g, "restart-uplink")
    s.use(g, "read-telemetry")
    log = s.stations[RIDGE].log
    assert verify_chain(log)["ok"]
    log[0]["detail"] = "edited"
    assert verify_chain(log) == {"ok": False, "broken_at": 1, "entries": 2}


def test_summary_citing_unknown_ids_is_rejected(monkeypatch):
    s, g = granted()
    s.set_link(RIDGE, False)
    s.offboard("tech-maya")
    s.use(g, "push-config")
    s.set_link(RIDGE, True)
    monkeypatch.setattr(evidence.llm, "chat",
                        lambda *a, **k: {"text": "Grant G-999 was abused.", "tier": "free", "label": "m"})
    assert evidence.summarise(s, True)["summary"]["tier"] == "offline"
    monkeypatch.setattr(evidence.llm, "chat",
                        lambda *a, **k: {"text": f"Grant {g} ran after offboarding.", "tier": "free", "label": "m"})
    assert evidence.summarise(s, True)["summary"]["tier"] == "free"
    monkeypatch.setattr(evidence.llm, "chat",
                        lambda *a, **k: {"text": "Something happened.", "tier": "fallback", "label": "m"})
    assert evidence.summarise(s, True)["summary"]["tier"] == "offline"
