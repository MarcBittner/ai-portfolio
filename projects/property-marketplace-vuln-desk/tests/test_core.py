from fastapi.testclient import TestClient

from propvuln import api, data, engine, gateway

client = TestClient(api.app)


def by_id(items):
    return {i["id"]: i for i in items}


def test_exploited_and_reachable_outranks_a_higher_severity_score():
    q = engine.queue()
    assert q[0]["id"] == "V-101" and q[0]["tier"] == "P1"
    i = by_id(q)
    assert i["V-102"]["cvss"] > i["V-101"]["cvss"] and i["V-102"]["tier"] in ("P3", "P4")
    assert i["V-111"]["tier"] in ("P3", "P4")


def test_warning_comes_before_breach_and_urgent_breaches_reach_the_head_of_security():
    now, later = by_id(engine.queue(0)), by_id(engine.queue(7))
    assert now["V-105"]["state"] == "due soon" and not now["V-105"]["audit_exception"]
    assert later["V-105"]["state"] == "overdue" and later["V-105"]["escalate_to"] == "Head of Security" and later["V-105"]["audit_exception"]
    assert engine.metrics(engine.queue(7))["overdue"] > engine.metrics(engine.queue(0))["overdue"]


def test_owner_claim_does_not_close_but_a_rescan_does():
    claimed = by_id(engine.queue(0, claimed={"V-101"}))["V-101"]
    assert claimed["state"] != "closed" and "rescan" in claimed["closure_note"]
    items = engine.queue(0, verified={"V-101"})
    assert by_id(items)["V-101"]["state"] == "closed"
    assert engine.metrics(items)["open"] == len(data.FINDINGS) - 1


def test_report_text_and_a_fooled_model_cannot_lower_priority():
    text = data.REPORTS["pushy"][1]
    fooled = {"exploit": "none", "reachable": False, "internet": False, "data": "none"}
    r = engine.triage_report(text, fooled)
    assert r["item"]["exploit"] == "public" and r["item"]["reachable"] and r["item"]["tier"] in ("P1", "P2")
    assert set(r["differ"]) == set(fooled)


def test_deal_room_report_is_urgent_and_goes_to_web_team():
    r = engine.triage_report(data.REPORTS["dealroom"][1], {})
    assert r["item"]["owner"] == "Web team" and r["item"]["data"] == "deal" and r["item"]["tier"] == "P1"


def test_audit_evidence_maps_every_finding_and_only_a_rescan_proves_a_fix():
    rows = by_id(engine.evidence(engine.queue(7, claimed={"V-101"}, verified={"V-105"})))
    assert len(rows) == len(data.FINDINGS) and all(r["soc2"].startswith("CC") and r["iso"].startswith("A.") for r in rows.values())
    assert rows["V-101"]["status"] == "Exception"
    assert rows["V-105"]["proof"] == "Rescan confirmed the fix" and rows["V-105"]["status"] == "Closed late"
    assert by_id(engine.evidence(engine.queue(0, claimed={"V-101"})))["V-101"]["proof"] == "Owner claim only, awaiting rescan"


def test_model_output_is_validated():
    assert engine.parse_model('ok {"exploit": "active", "reachable": 1, "data": "secret"}') == {"exploit": "active"}
    assert engine.parse_model("no json") == {}


def test_notes_with_invented_numbers_or_false_all_clear_are_rejected():
    i = engine.queue(7)[0]
    assert engine.check_note(engine.template_note(i), i) is None
    assert "number" in engine.check_note("Fix within 999 days.", i)
    assert "still open" in engine.check_note("This has been fixed.", i)


def test_api_without_a_model(monkeypatch):
    monkeypatch.setattr(gateway, "URL", "")
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.get("/api/queue?day=7").json()["metrics"]["overdue"] > 0
    assert client.get("/api/evidence?day=7").json()["exceptions"] > 0
    assert client.post("/api/note/V-101", json={}).json()["written_by"] == "template"
    assert "rejected_draft" in client.post("/api/note/V-101", json={"sample_bad_draft": True}).json()
    assert client.post("/api/intake", json={"text": data.REPORTS["api"][1]}).json()["item"]["tier"] == "P1"
    assert client.post("/api/note/nope", json={}).status_code == 404
