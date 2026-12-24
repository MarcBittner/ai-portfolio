import pytest
from fastapi.testclient import TestClient

from netdesk import engine
from netdesk.api import app
from netdesk.sites import TICKETS

client = TestClient(app)


def run(state, ticket):
    return engine.trace(state, ticket["site"], ticket["client"], ticket["dest"], ticket["port"])


@pytest.mark.parametrize(
    ("ticket", "steps"),
    [("INC-2041", ["Uplink trunk", "Firewall"]), ("INC-2042", ["DHCP"]), ("INC-2043", ["Switch port"]),
     ("INC-2044", ["VPN to HQ"]), ("REQ-318", ["Access group"])],
)
def test_each_ticket_stops_where_the_fault_is_and_clears(ticket, steps):
    t = next(t for t in TICKETS if t["id"] == ticket)
    state, seen = engine.replay([], TICKETS), []
    while not (r := run(state, t))["ok"]:
        seen.append(next(c["step"] for c in r["checks"] if not c["ok"]))
        engine.apply(state, r["fix"]["id"])
    assert seen == steps


def test_all_changes_leave_no_open_ticket_or_finding():
    state = engine.replay([], TICKETS)
    while fixes := engine.available(state, TICKETS):
        engine.apply(state, next(iter(fixes)))
    assert all(run(state, t)["ok"] for t in TICKETS)
    assert all(r["ok"] for r in engine.audit(state))


def test_guest_reaches_inside_until_the_temporary_rule_is_removed():
    body = {"site": "MEM", "client": "ssid:Guest", "dest": "wms.corp.example", "applied": []}
    assert client.post("/api/test", json=body).json()["ok"]
    body["applied"] = ["guest:MEM"]
    assert not client.post("/api/test", json=body).json()["ok"]


def test_a_change_nothing_calls_for_is_refused():
    assert client.post("/api/desk", json={"applied": ["trunk:MEM:30"]}).status_code == 409
    assert client.post("/api/desk", json={"applied": ["nonsense"]}).status_code == 409


def test_unknown_test_input_is_refused():
    body = {"site": "XXX", "client": "ssid:Staff", "dest": "wms.corp.example"}
    assert client.post("/api/test", json=body).status_code == 422


def test_desk_and_page():
    d = client.post("/api/desk", json={"applied": []}).json()
    assert len(d["tickets"]) == 5 and sum(s["open"] for s in d["sites"]) == 5
    assert "Site network triage desk" in client.get("/").text
    assert client.get("/health").json() == {"ok": True}
