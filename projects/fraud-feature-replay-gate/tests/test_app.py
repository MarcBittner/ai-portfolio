import json
import threading

import pytest
from fastapi.testclient import TestClient

from replaygate import main

client = TestClient(main.app)
PRESET = {p["id"]: p["sql"] for p in client.get("/api/setup").json()["presets"]}


def lines(**body):
    r = client.post("/api/run", json=body)
    assert r.status_code == 200, r.text
    return [json.loads(x) for x in r.text.splitlines()]


def result(**body):
    return lines(**body)[-1]["result"]


def dollars(*values):
    return [round(v) for v in values]


def test_the_submitted_feature_is_stopped():
    r = result(sql=PRESET["submitted"])
    assert r["code"] == "fix"
    assert dollars(r["loss_live"], r["saved_claim"], r["saved_real"]) == [20713, 19255, 6746]
    assert (r["changed"], r["replayed"], r["changed_fraud"], r["fraud"]) == (898, 63705, 143, 172)


def test_the_dispute_date_is_not_enough():
    r = result(sql=PRESET["dispute"])
    assert r["code"] == "fix"
    assert r["changed"] == 422
    late = r["examples"][0]["related"]["rows"]
    cutoff = r["examples"][0]["cutoff"]
    assert any(c["disputed"] < cutoff <= c["loaded"] for c in late)


def test_the_rows_that_came_too_late_add_up_to_the_value_in_the_backfill():
    """The submitted feature counts every chargeback at the address but the order's own."""
    x = result(sql=PRESET["submitted"])["examples"][0]
    r = x["related"]
    assert (x["backfill"], x["checkout"]) == (5, 0)
    assert r["own"] and r["late"] + r["loaded"] - r["own"] == x["backfill"]


def test_the_load_date_lets_it_through():
    r = result(sql=PRESET["load"])
    assert (r["code"], r["changed"], r["examples"]) == ("ready", 0, [])
    assert r["saved_claim"] == r["saved_real"]
    assert round(r["saved_real"]) == 12173


def test_a_clean_feature_can_still_be_worse():
    assert result(sql=PRESET["device"])["code"] == "worse"


def test_weeks_whose_chargebacks_are_still_on_their_way_are_not_judged():
    r = result(sql=PRESET["load"], window="newest")
    assert r["code"] == "wait"
    assert "29%" in r["reason"]


def test_a_constant_adds_nothing():
    r = result(sql="SELECT order_id, 1 AS value FROM orders")
    assert (r["code"], round(r["saved_real"])) == ("unproven", 0)


def test_the_estimate_of_loss_can_be_added_up_from_the_log():
    e = main.experiment()
    _, test = e.rows("settled")
    declined_all = sum(a * w for a, f, w in zip(e.amount[test], e.fraud[test], e.weight[test], strict=True) if f)
    base = e.base["settled"]
    cut = sorted(range(len(base)), key=lambda i: (base[i], i))[:round(.96 * len(base))]
    by_hand = sum(e.amount[test][i] * e.weight[test][i] for i in cut if e.fraud[test][i])
    assert by_hand == pytest.approx(result(sql=PRESET["load"])["loss_live"])
    assert by_hand < declined_all


def test_progress_reaches_the_last_day():
    sql = PRESET["load"] + "\n-- not cached"
    seen = [x for x in lines(sql=sql) if "day" in x]
    assert seen[-1] == {"day": 266, "days": 266}


def test_wrong_sql_is_answered_in_words_and_the_next_run_works():
    assert "Read from orders" in lines(sql="SELECT * FROM secrets")[-1]["error"]
    assert "result" in lines(sql=PRESET["load"])[-1]


@pytest.mark.parametrize("body", [{}, {"sql": 5}, {"sql": "SELECT 1", "approve": 12},
                                  {"sql": "SELECT 1", "window": "x"}])
def test_a_bad_request_is_422_with_a_sentence(body):
    r = client.post("/api/run", json=body)
    assert r.status_code == 422
    assert r.json()["error"].startswith("The request is not complete")


def test_a_very_long_query_is_told_the_limit():
    r = client.post("/api/run", json={"sql": "x" * 20_001})
    assert r.json()["error"] == "The query is longer than 6,000 characters."


@pytest.mark.parametrize("sql", ["SELECT order_id, 1 AS value FROM orders WHERE false",
                                 "SELECT order_id, 1e999 AS value FROM orders"])
def test_a_feature_without_values_is_refused_in_words(sql):
    assert "no value for the training orders" in lines(sql=sql)[-1]["error"]


@pytest.mark.parametrize("preset", ["submitted", "dispute", "load", "device"])
def test_the_saving_is_the_difference_of_the_figures_on_the_page(preset):
    r = result(sql=PRESET[preset])
    live, claim, real = dollars(r["loss_live"], r["loss_claim"], r["loss_real"])
    assert (r["saved_claim"], r["saved_real"]) == (live - claim, live - real)


def test_the_advice_fits_a_join_that_already_has_a_date():
    r = result(sql=PRESET["dispute"])
    assert "without a time limit" not in r["next"]
    assert "loaded_at < o.cutoff_at" in r["next"]
    assert "below" not in r["next"], "the copied review note has nothing below it"


def test_two_visitors_at_once_get_their_own_answer():
    got = {}
    jobs = [threading.Thread(target=lambda k=k: got.update({k: result(sql=PRESET[k])["code"]}))
            for k in ("submitted", "load", "device")]
    for j in jobs:
        j.start()
    for j in jobs:
        j.join()
    assert got == {"submitted": "fix", "load": "ready", "device": "worse"}


def test_a_full_queue_says_so(monkeypatch):
    monkeypatch.setattr(main, "_places", threading.BoundedSemaphore(1))
    assert main._places.acquire(blocking=False)
    r = client.post("/api/run", json={"sql": PRESET["load"]})
    assert r.status_code == 429
    assert "Try again" in r.json()["error"]


def test_health():
    assert client.get("/health").status_code == 200


def test_the_second_in_line_is_told_that_it_waits():
    e = main.experiment()
    e.lock.acquire()
    threading.Timer(.5, e.lock.release).start()
    assert lines(sql=PRESET["load"])[0] == {"day": 0, "days": 0}
