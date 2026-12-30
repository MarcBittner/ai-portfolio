import pytest
from fastapi.testclient import TestClient

from merchantwatch import data, engine
from merchantwatch.api import app

client = TestClient(app)
LATE = "late_rate"


def who(name="visitor-aaaaaaaa"):
    return {"X-Visitor": name}


def rule(threshold, key=LATE, window=14, min_orders=100):
    return {"key": key, "window": window, "threshold": threshold, "min_orders": min_orders}


def flat(days, late_from=None, orders=20):
    rows = []
    for d in range(days):
        late = 6 if late_from is not None and d >= late_from else 0
        rows.append({"orders": orders, "first_due": 20, "first_late": late, "refunds": 0, "disputes": 0})
    return rows


def test_alert_opens_once_while_the_problem_lasts():
    merchants = [{"id": "m1", "name": "One", "series": flat(60, late_from=30)}]
    found = engine.alerts(merchants, [rule(0.1)])
    assert [a["merchant"] for a in found] == ["m1"]
    assert 30 <= found[0]["day"] < 40


def test_small_merchants_do_not_alert():
    merchants = [{"id": "m1", "name": "One", "series": flat(60, late_from=30, orders=2)}]
    assert engine.alerts(merchants, [rule(0.1)]) == []


def test_tighter_late_rule_finds_the_slow_decline_sooner():
    merchants = data.sample()
    loose = engine.score(merchants, engine.alerts(merchants, [rule(0.12)]))
    tight = engine.score(merchants, engine.alerts(merchants, [rule(0.08)]))
    assert tight["days_to_alert"]["m04"] < loose["days_to_alert"].get("m04", 999)


def test_default_rules_raise_the_honest_sale_as_a_false_alarm():
    merchants = data.sample()
    result = engine.score(merchants, engine.alerts(merchants, engine.DEFAULTS))
    assert "m05" in result["false_merchants"]
    assert set(result["days_to_alert"]) >= {"m01", "m02", "m03"}


def test_decision_and_published_rule_belong_to_one_visitor():
    state = client.get("/api/state", headers=who()).json()
    first = state["alerts"][0]["id"]
    client.post(f"/api/alerts/{first}", json={"status": "false_alarm", "note": "sale"}, headers=who())
    client.post("/api/monitors", json=rule(0.08), headers=who())
    mine = client.get("/api/state", headers=who()).json()
    other = client.get("/api/state", headers=who("visitor-bbbbbbbb")).json()
    monitor, merchant, day = first.split(":")
    [moved] = [a for a in mine["alerts"] if (a["monitor"], a["merchant"]) == (monitor, merchant)]
    assert moved["day"] != int(day)
    assert moved["status"] == "false_alarm"
    assert next(m for m in mine["monitors"] if m["key"] == LATE)["threshold"] == 0.08
    assert {a["status"] for a in other["alerts"]} == {"open"}
    assert next(m for m in other["monitors"] if m["key"] == LATE)["threshold"] == 0.12


def test_own_csv_replaces_the_sample():
    lines = ["merchant,date,orders,first_due,first_late,refunds,disputes"]
    lines += [f"Corner Shop,2026-01-{d:02d},20,20,{6 if d > 14 else 0},0,0" for d in range(1, 32)]
    res = client.post("/api/data", json={"csv": "\n".join(lines)}, headers=who("visitor-cccccccc"))
    assert res.status_code == 200
    state = client.get("/api/state", headers=who("visitor-cccccccc")).json()
    assert state["source"] == "yours"
    assert {a["name"] for a in state["alerts"]} == {"Corner Shop"}


HEAD = "merchant,date,orders,first_due,first_late,refunds,disputes"


@pytest.mark.parametrize("csv", ["", "merchant,date\nA,2026-01-01", HEAD + "\nA,2026-01-01,x,1,1,1,1"])
def test_bad_csv_names_the_field(csv):
    res = client.post("/api/data", json={"csv": csv}, headers=who())
    assert res.status_code == 422
    assert "csv" in res.json()["detail"]
