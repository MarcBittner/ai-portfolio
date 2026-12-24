from fastapi.testclient import TestClient

from netdesk import firewall, wan
from netdesk.api import app

client = TestClient(app)


def site(result, sid):
    return next(s for s in result["sites"] if s["id"] == sid)


def states(result, sid):
    return {x["id"]: x["state"] for x in site(result, sid)["services"]}


def test_everything_runs_on_a_normal_day():
    result = wan.simulate([])
    assert all(x["state"] == "ok" for s in result["sites"] for x in s["services"])


def test_low_priority_traffic_is_shed_first_on_backup():
    got = states(wan.simulate(["circuit:east-fib"]), "east")
    assert (got["pay"], got["voice"], got["wms"], got["guest"]) == ("ok", "ok", "degraded", "down")


def test_two_circuits_from_one_carrier_fail_together_until_fixed():
    assert site(wan.simulate(["carrier:Metrocable"]), "south")["active"] is None
    assert site(wan.simulate(["carrier:Metrocable"], ("south-carrier",)), "south")["active"] == "south-cab"


def test_second_edge_removes_the_single_point_of_failure():
    assert site(wan.simulate(["edge:west-edge-1"]), "west")["active"] is None
    assert site(wan.simulate(["edge:west-edge-1"], ("west-edge",)), "west")["active"] == "west-lte"


def test_every_fix_together_leaves_no_site_offline_from_one_failure():
    assert any(r["offline"] for r in wan.risk_scan())
    assert not any(r["offline"] for r in wan.risk_scan(tuple(wan.FIXES)))


def test_temporary_rule_lets_guests_reach_card_data():
    hit = firewall.decide(firewall.RULES, "guest", "carddata", "443")
    assert (hit.name, hit.action) == ("temp-printer-fix", "allow")
    assert any(r.name == "block-guest-cde" for r, _ in firewall.shadowed(firewall.RULES))


def test_proposed_rules_meet_every_requirement():
    result = firewall.audit(True)
    assert all(c["passes"] for c in result["checks"])
    assert not [f for f in result["findings"] if f["severity"] != "low"]
    assert len(result["change"]["apply"]) == len(result["change"]["rollback"]) == 4


def test_api():
    assert client.get("/health").json() == {"ok": True}
    assert "Site failover" in client.get("/").text
    assert client.get("/api/network", params={"fail": "nope"}).status_code == 422
    assert client.get("/api/change", params={"target": "edge:west-edge-1"}).json()["verdict"] == "Do not run as planned"
    r = client.get("/api/firewall/test", params={"src": "guest", "dst": "carddata", "port": "443", "fixed": True})
    assert r.json() == {"action": "deny", "rule": "block-guest-cde"}
