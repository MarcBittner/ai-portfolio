"""The forecast, the failure and the recovery: what a repair may do and what the server refuses."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from slowfault import repair, report, sim
from slowfault.app import create_app


@pytest.fixture
def client():
    return TestClient(create_app())


def result(client, choice="quiet", week=1):
    return client.get(f"/api/result?week={week}&choice={choice}").json()


def approve(client, customer, choice="quiet", yes=True):
    return client.post("/api/approve", json={"week": 1, "choice": choice, "customer": customer, "yes": yes})


def test_a_customer_without_the_change_is_never_on_the_list():
    _, _, obs, found, ahead = report.run(1)
    cause = next(c for c in found.candidates if c.change == found.causes[0])
    listed = {f.customer for f in ahead}
    assert listed == set(cause.when) - set(found.failed)
    for choice in repair.CHOICES:
        assert {p.customer for p in repair.plan(obs, found, ahead, choice)} == listed


def test_the_span_holds_the_simulated_failure():
    _, world, obs, _, ahead = report.run(1)
    now = obs.hour(obs.now)
    soon = [f for f in ahead if f.middle is not None and f.middle < now + 7 * 24]
    assert len(soon) == 4
    for f in soon:
        truth = next(h for h in world.fail_hours[f.customer] if h >= now)
        assert f.earliest - 1 <= truth <= f.latest + 1


def test_the_smaller_step_buys_the_time_the_page_says():
    scenario, world, obs, found, ahead = report.run(1)
    first = next(p for p in repair.plan(obs, found, ahead, "quiet") if p.raise_first)
    assert first.forecast.earliest <= first.when  # full before its next quiet hour
    raised = sim.simulate(scenario, (sim.Action(first.customer, obs.hour(obs.now), "raise"),))
    gained = raised.fail_hours[first.customer][0] - world.fail_hours[first.customer][0]
    assert first.raise_buys_hours <= gained <= first.raise_buys_hours + 12
    assert raised.fail_hours[first.customer][0] > first.when


def test_each_choice_costs_something(client):
    quiet, now, saturday = (result(client, c) for c in ("quiet", "now", "saturday"))
    assert sum(r["raise_first"] for r in quiet["rows"]) == 1 and not any(r["fails_before"] for r in quiet["rows"])
    assert sum(r["refused"] for r in now["rows"]) == 1
    assert sum(r["fails_before"] for r in saturday["rows"]) == 3
    assert quiet["week_line"]["with"] == [] and len(quiet["week_line"]["without"]) == 4
    assert len(saturday["week_line"]["with"]) == 3


def test_a_repair_in_the_busy_hour_is_refused_by_the_server(client):
    row = next(r for r in result(client, "now")["rows"] if r["refused"])
    assert row["touches"].startswith("Refused: it is this customer's busiest hour")
    answer = approve(client, row["customer"], "now")
    assert answer.status_code == 409 and answer.json()["detail"] == row["touches"]
    assert result(client, "now")["repairs"]["runs"] == []


def test_the_server_keeps_order_asks_for_a_yes_and_knows_who_is_listed(client):
    order = [result(client)["repairs"]["next"]["customer"]]
    assert approve(client, order[0], yes=False).status_code == 409
    assert approve(client, "c00").status_code == 409  # failed already, not on the list
    assert approve(client, "c20").status_code == 409  # never got the change
    assert approve(client, "c04").status_code == 409  # not its turn
    done = approve(client, order[0]).json()["repairs"]
    assert done["runs"][0]["fell"] and done["next"]["customer"] != order[0]
    assert approve(client, order[0]).status_code == 409
    assert approve(client, done["next"]["customer"]).status_code == 200


def test_if_the_line_does_not_fall_the_rest_stays_shut():
    client = TestClient(create_app(broken_first=True))
    first = result(client)["repairs"]["next"]["customer"]
    repairs = approve(client, first).json()["repairs"]
    assert repairs["runs"][0]["fell"] is False and repairs["stopped"] and repairs["next"] is None
    refused = approve(client, "c04")
    assert refused.status_code == 409 and "stay shut" in refused.json()["detail"]


def test_two_visitors_do_not_see_each_other_and_reset_brings_back_the_start():
    app = create_app()
    a, b = TestClient(app), TestClient(app)
    first = result(a)["repairs"]["next"]["customer"]
    approve(a, first)
    assert len(result(a)["repairs"]["runs"]) == 1
    assert result(b)["repairs"]["runs"] == []
    assert a.post("/api/reset").status_code == 200
    assert result(a)["repairs"]["runs"] == []


def test_the_drawing_shows_the_run():
    _, _, obs, found, _ = report.run(1)
    drawing = report.result(1, "quiet")["drawing"]
    assert len(drawing["lines"]) == 9 and sum(line["failed"] for line in drawing["lines"]) == 3
    first = len(obs.values[0, 0]) - 24 * drawing["days"]
    for line in drawing["lines"]:
        customer = next(c for c, name in obs.names.items() if name == line["name"])
        series = obs.series(customer, found.measure)
        assert line["values"][-1] == round(float(series[-24:].max()), 1)
        assert line["values"][0] == round(float(series[first : first + 24].max()), 1)
        if line["failed"]:
            assert line["fail_at"] >= 97


def test_pages_health_and_bad_input(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert "Look for a shared cause" in client.get("/").text
    assert client.get("/api/result?week=9").status_code == 422
    assert client.get("/api/result?choice=tomorrow").status_code == 422
    assert approve(client, "x" * 50).status_code == 422
    assert client.get("/api/inputs?week=2").json()["tickets"][0]["what"] == "Bookings fail to save"


def test_the_saved_count_is_complete():
    saved = json.loads((Path(__file__).parents[1] / "src" / "slowfault" / "count.json").read_text())
    for kind in saved["kinds"]:
        for way in ("finder", "last_change", "common_change"):
            assert sum(kind[way].values()) == kind["weeks"] == 75
    assert saved["seconds"] < 60
