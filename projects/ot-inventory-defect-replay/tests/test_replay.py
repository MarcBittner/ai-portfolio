import pytest
from fastapi.testclient import TestClient

from otreplay.app import app
from otreplay.tickets import FIXES, TICKETS

client = TestClient(app)
EXPECTED = {"FED-1041": ("stable_identity", "one_record", 7), "FED-1057": ("idempotent", "one_alert", 10),
            "FED-1062": ("event_time", "newest_firmware", 9)}


@pytest.mark.parametrize("ticket", EXPECTED)
def test_each_defect_reproduces_and_only_its_fix_clears_it(ticket):
    fix, check, step = EXPECTED[ticket]
    broken = client.post("/api/replay", json={"ticket": ticket}).json()
    assert broken["first_divergence"] == step
    assert [c["id"] for c in broken["checks"] if not c["passed"]] == [check]
    for name in FIXES:
        result = client.post("/api/replay", json={"ticket": ticket, "fixes": [name]}).json()
        assert all(c["passed"] for c in result["checks"]) == (name == fix)


def test_only_all_three_fixes_pass_every_capture():
    assert client.post("/api/validate", json={"fixes": list(FIXES)}).json()["passed"]
    for left_out in FIXES:
        rest = [f for f in FIXES if f != left_out]
        assert not client.post("/api/validate", json={"fixes": rest}).json()["passed"]


@pytest.mark.parametrize("ticket", [t["id"] for t in TICKETS])
def test_report_drops_customer_identifiers(ticket):
    body = {"ticket": ticket, "fixes": list(FIXES)}
    clean = client.post("/api/report", json=body).json()
    assert clean["identifiers_in_report"] == 0
    for event in TICKETS[[t["id"] for t in TICKETS].index(ticket)]["events"]:
        for field in ("site", "mac", "ip", "hostname", "peer"):
            assert not event.get(field) or event[field] not in clean["markdown"]
    raw = client.post("/api/report", json={**body, "redact": False}).json()
    assert raw["identifiers_in_report"] > 0


def test_bad_input():
    assert client.post("/api/replay", json={"ticket": "nope"}).status_code == 404
    assert client.post("/api/validate", json={"fixes": ["x"]}).status_code == 422
    assert client.get("/health").json() == {"status": "ok", "consumer": True}
