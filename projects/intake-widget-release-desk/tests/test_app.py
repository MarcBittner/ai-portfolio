from fastapi.testclient import TestClient

from releasedesk.api import create_app
from releasedesk.contract import CHANGES, check

S = {"x-session": "visitor-one-123"}
OTHER = {"x-session": "visitor-two-456"}
INTAKE = {"chief_complaint": "Short of breath today", "symptom_days": 1, "allergies": "none", "consent": True}


def client():
    return TestClient(create_app())


def send(c, key="request-key-1", session=S, **over):
    return c.post("/api/encounters", json={**INTAKE, **over}, headers={**session, "idempotency-key": key})


def test_red_flag_visit_is_urgent_first_in_the_queue_and_private_to_its_visitor():
    c = client()
    enc = send(c).json()
    assert enc["urgency"] == "urgent" and enc["created"]
    assert c.get("/api/encounters", headers=S).json()[0]["id"] == enc["id"]
    assert enc["id"] not in [e["id"] for e in c.get("/api/encounters", headers=OTHER).json()]
    assert c.post(f"/api/encounters/{enc['id']}/deliver", headers=OTHER).status_code == 404


def test_same_request_twice_makes_one_visit():
    c = client()
    first, again = send(c).json(), send(c).json()
    assert again["id"] == first["id"] and not again["created"]


def test_nothing_is_stored_without_consent():
    c = client()
    assert send(c, consent=False).status_code == 422
    assert len(c.get("/api/encounters", headers=S).json()) == 3


def test_partner_delivery_retries_once_and_never_sends_twice():
    c = client()
    i = send(c).json()["id"]
    for _ in range(3):
        enc = c.post(f"/api/encounters/{i}/deliver", headers=S).json()
    assert [a["outcome"] for a in enc["attempts"]] == ["timed out", "delivered"]


def test_breaking_changes_are_blocked_and_name_who_breaks():
    r = check(["rename_complaint"], [], [])
    assert r["release"] == "blocked" and r["version"] == "2.0.0"
    broken = {c["name"] for c in r["consumers"] if c["breaks"]}
    assert broken == {"Patient widget 1.4", "Employer app, widget 1.2", "Clinician portal", "Partner record sync", "Intake model pipeline"}
    old_only = check(["require_pharmacy"], [], [])
    assert [c["name"] for c in old_only["consumers"] if c["breaks"]] == ["Employer app, widget 1.2"]


def test_every_shim_clears_its_change():
    for change, spec in CHANGES.items():
        r = check([change], [change] if "shim" in spec else [], [])
        assert r["release"] == "clear" and r["version"] == "1.5.0", change
        if "shim" in spec:
            assert check([change], [], [])["release"] == "blocked", change


def test_release_check_endpoint_replays_the_visitors_visits():
    c = client()
    send(c)
    r = c.post("/api/release-check", json={"changes": ["add_same_day"]}, headers=S).json()
    assert r["release"] == "blocked" and r["replayed"] == 4
