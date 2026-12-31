from fastapi.testclient import TestClient

from secgate.api import app

client = TestClient(app)


def review(company, *actions):
    r = client.post("/api/review", json={"company": company, "actions": list(actions)})
    assert r.status_code == 200
    return r.json()


def row(d, fid):
    return next(r for r in d["rows"] if r["id"] == fid)


def gate(d, gid):
    return next(g for g in d["gates"] if g["id"] == gid)


def act(fid, kind, role="director", days=30):
    return {"finding": fid, "kind": kind, "role": role, "days": days}


def records(*ids):
    return [act(i, "record") for i in ids]


def test_a_statement_does_not_close_a_finding_and_a_record_does():
    said = review("harbor", act("mfa", "statement"))
    assert row(said, "mfa")["status"] == "claimed"
    assert "mfa" in gate(said, "tenant")["blockers"]
    shown = review("harbor", act("mfa", "record"))
    assert row(shown, "mfa")["status"] == "closed"
    assert "mfa" not in gate(shown, "tenant")["blockers"]


def test_only_the_executive_accepts_a_risk():
    for role in ("director", "it"):
        refused = review("harbor", act("vpn", "accept", role))
        assert "cannot accept" in refused["refusal"]["why"]
        assert row(refused, "vpn")["status"] == "open"
    taken = review("harbor", act("vpn", "accept", "executive"))
    assert taken["refusal"] is None
    assert row(taken, "vpn")["accepted_until"] == "2027-01-29"


def test_a_high_risk_cannot_be_accepted_longer_than_90_days():
    assert review("harbor", act("vpn", "accept", "executive", 90))["refusal"] is None
    assert "at most 90 days" in review("harbor", act("vpn", "accept", "executive", 91))["refusal"]["why"]


def test_accepted_risk_opens_the_tenant_but_never_the_cui_enclave():
    accepted = act("mfa", "accept", "executive")
    assert gate(review("harbor", accepted, *records("vpn", "leavers", "edr")), "tenant")["state"] == "open with accepted risk"
    cui = gate(review("harbor", accepted, *records("edr", "ai", "admin", "logs", "ssp", "ir")), "cui")
    assert (cui["state"], cui["blockers"]) == ("blocked", ["mfa"])


def test_cui_enclave_opens_on_records_only():
    assert gate(review("harbor", *records("mfa", "edr", "ai", "admin", "logs", "ssp", "ir")), "cui")["state"] == "open"
    assert gate(review("prairie"), "cui")["state"] == "not asked"


def test_fix_dates_follow_the_score_and_late_ones_are_marked():
    d = review("harbor")
    assert row(d, "mfa")["due"] == "2026-12-16" and row(d, "mfa")["overdue"]
    assert row(d, "training")["due"] == "2027-05-15" and not row(d, "training")["overdue"]


def test_wrong_input_names_the_field():
    r = client.post("/api/review", json={"company": "acme"})
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"][-1] == "company"
