import pytest
from fastapi.testclient import TestClient

from releasegate import gate
from releasegate.api import app

client = TestClient(app)


def sites(**body):
    answer = client.post("/api/run", json=body)
    assert answer.status_code == 200, answer.text
    return {s["key"]: s for s in answer.json()["sites"]}


def row(events, shipped, candidate):
    return {"slice": "x", "events": events, "shipped_found": shipped, "candidate_found": candidate}


def test_a_slice_passes_only_when_a_large_drop_is_ruled_out():
    assert gate.judge(row(20000, 19000, 19000), 0.01, 100)["verdict"] == "pass"
    assert gate.judge(row(200, 190, 190), 0.01, 100)["verdict"] == "unproven"
    assert gate.judge(row(2000, 1900, 1780), 0.01, 100)["verdict"] == "worse"
    assert gate.judge(row(50, 49, 49), 0.01, 100)["verdict"] == "few"


def test_the_events_it_asks_for_are_enough_to_decide():
    open_slice = gate.judge(row(200, 190, 191), 0.01, 100)
    n = open_slice["events_needed"]
    assert n > 200
    assert gate.judge(row(n, round(n * 0.95), round(n * 0.955)), 0.01, 100)["verdict"] == "pass"


def test_default_run_ships_two_sites_and_holds_the_third_for_data():
    result = sites()
    assert [result[k]["decision"] for k in ("harbor", "midtown", "station")] == ["ship", "ship", "hold"]
    assert result["station"]["reasons"][0].startswith("Not proven for people")


def test_a_drop_on_one_site_holds_that_site():
    station = sites(candidate="relabel")["station"]
    assert station["decision"] == "hold"
    assert any("Worse on" in r and "cyclists" in r for r in station["reasons"])


def test_latency_over_budget_holds_every_site_and_a_lower_precision_fixes_it():
    assert all("Too slow" in s["reasons"][0] for s in sites(candidate="large", precision="fp32").values())
    assert not any("Too slow" in r for s in sites(candidate="large", precision="fp16").values() for r in s["reasons"])


def test_eight_bit_costs_recall_at_night():
    worse = client.post("/api/run", json={"precision": "int8"}).json()["slices"]
    assert any(r["condition"] == "night" and r["verdict"] == "worse" for r in worse)


def test_a_clear_rise_in_false_detections_is_reported():
    assert any("False detections up" in r for r in sites(candidate="relabel")["midtown"]["reasons"])
    assert not gate.false_alarms(8, 10, 0.1)["over"]


def test_own_results_are_judged_and_bad_input_names_line_and_field():
    good = "slice,events,shipped_found,candidate_found\nnight riders,2000,1900,1780"
    assert client.post("/api/check", json={"csv": good}).json()["slices"][0]["verdict"] == "worse"
    for bad, say in (("slice,events\na,1", "Line 1"), (good.replace("1780", "x"), "Line 2: candidate_found"),
                     (good.replace("1780", "2001"), "cannot be more than events"), (good.replace("2000", "0"), "Line 2: events")):
        answer = client.post("/api/check", json={"csv": bad})
        assert answer.status_code == 422 and say in answer.json()["detail"], bad
    assert client.post("/api/run", json={"candidate": "nope"}).status_code == 422
    assert client.post("/api/run", json={"budget_ms": 0}).json()["detail"].startswith("budget_ms")


@pytest.mark.parametrize("path", ["/", "/health", "/api/choices"])
def test_pages_answer(path):
    assert client.get(path).status_code == 200
