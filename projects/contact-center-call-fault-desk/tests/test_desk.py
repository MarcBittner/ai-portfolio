import pytest
from fastapi.testclient import TestClient

from desk.api import app
from desk.calls import TICKETS

client = TestClient(app)
FIXES = {
    "one-way-audio": ("vpn_udp_3478", "allowed", "Network"),
    "drops-at-15-min": ("session_refresh", "accept", "SIP signaling"),
    "claims-unanswered": ("profile_queues", "with Claims", "Contact-center configuration"),
    "blank-tickets": ("number_match", "digits only", "Integration"),
}


def replay(ticket, **settings):
    return client.post("/api/replay", json={"ticket": ticket, "settings": settings}).json()


@pytest.mark.parametrize("ticket", TICKETS)
def test_cause_is_named_and_only_the_right_fix_passes(ticket):
    key, value, layer = FIXES[ticket]
    wrong = TICKETS[ticket]["settings"][1]
    broken = replay(ticket)
    assert broken["before"]["failed"] > 0
    assert [f["layer"] for f in broken["before"]["findings"]] == [layer]
    other = replay(ticket, **{wrong["key"]: wrong["options"][1]})
    assert other["after"]["failed"] == broken["before"]["failed"]
    assert "Do not roll out" in other["report"]
    fixed = replay(ticket, **{key: value})
    assert fixed["after"]["failed"] == 0 and fixed["after"]["findings"] == []
    assert "Replay passed" in fixed["report"]


def test_pasted_records_get_the_same_finding():
    text = client.get("/api/example").json()["csv"]
    got = client.post("/api/check", json={"csv": text}).json()
    assert got["findings"][0]["layer"] == "SIP signaling"
    assert got["failed"] == got["findings"][0]["calls"]


@pytest.mark.parametrize(("body", "words"), [
    ({"csv": ""}, "Paste call records"),
    ({"csv": "call_id,site\nC-1,x"}, "Missing column"),
    ({"csv": "x" * 100_001}, "at most"),
])
def test_bad_records_are_refused_by_name(body, words):
    r = client.post("/api/check", json=body)
    assert r.status_code == 422 and r.json()["error"]["field"] == "csv" and words in r.json()["error"]["message"]


def test_bad_number_names_the_line():
    text = client.get("/api/example").json()["csv"].splitlines()
    cells = text[1].split(",")
    cells[9] = "soon"
    r = client.post("/api/check", json={"csv": "\n".join([text[0], ",".join(cells)])})
    assert "Line 2" in r.json()["error"]["message"]


def test_setting_not_offered_is_refused():
    r = client.post("/api/replay", json={"ticket": "one-way-audio", "settings": {"vpn_udp_3478": "maybe"}})
    assert r.status_code == 422 and r.json()["error"]["field"] == "vpn_udp_3478"
    assert client.post("/api/replay", json={"ticket": "nope"}).status_code == 422
