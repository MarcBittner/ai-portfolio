from fastapi.testclient import TestClient

from edgedesk import rules, traffic
from edgedesk.api import app

client = TestClient(app)
FIRST = {"on": ["rate", "datacenter", "script"]}
TUNED = {"on": ["rate", "datacenter", "script", "tool", "login", "hoard"], "allow": ["crawler", "partner", "agent"],
         "rate_limit": 500, "challenge": True, "app_sdk": True}


def trial(**body):
    r = client.post("/api/trial", json=body)
    assert r.status_code == 200
    return r.json()


def stopped(result):
    return {g["kind"]: g["stopped"] for g in result["groups"]}


def test_first_policy_stops_the_partner_feed_and_app_users():
    r = trial(**FIRST)
    assert stopped(r)["partner"] == 200 and stopped(r)["app"] == 400
    assert not any(c["met"] for c in r["criteria"][1:])


def test_tuned_policy_meets_every_criterion():
    r = trial(**TUNED)
    assert [c["met"] for c in r["criteria"]] == [True, True, True]
    assert "3 of 3 success criteria met" in r["readout"]
    assert "Password stuffing: 80 of 680 get through" in r["readout"]


def test_each_bot_needs_its_own_rule():
    assert stopped(trial(on=["script"]))["hoarder"] == 0
    assert stopped(trial(on=["hoard"]))["hoarder"] == 200


def test_no_rule_reads_the_answer_key():
    hour = traffic.hour()
    blind = [traffic.Request(**{**r.__dict__, "kind": ""}) for r in hour]
    policy = {"on": set(TUNED["on"]), "allow": {"crawler"}, "rate_limit": 100, "challenge": True, "app_sdk": False}
    assert rules.decide(blind, **policy) == rules.decide(hour, **policy)


def test_monitor_mode_and_audience_change_the_wording():
    assert "nothing was stopped" in trial(**FIRST)["readout"]
    live = trial(monitor=False, audience="executive", **FIRST)["readout"]
    assert "nothing was stopped" not in live and "real customers that were stopped" in live


def test_plan_follows_discovery_and_bad_input_is_refused():
    assert any("app release" in g for g in trial()["plan"]["gaps"])
    assert not any("app release" in g for g in trial(app=False)["plan"]["gaps"])
    assert client.post("/api/trial", json={"edge": "apache"}).status_code == 422


def test_page_and_health():
    assert "Edge trial desk" in client.get("/").text
    assert client.get("/health").json() == {"ok": True}
