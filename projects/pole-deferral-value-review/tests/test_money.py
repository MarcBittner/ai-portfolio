import json
from pathlib import Path

import pytest

from polereview.workspace import Workspace

DATA = Path(__file__).parents[1] / "data"
STEPS = ("planned", "proven", "used", "booked")


@pytest.fixture(scope="module")
def sample():
    return Workspace.sample(DATA)


@pytest.fixture
def w(sample):
    return sample.copy()


def value(w, step):
    return w.summary()["values"][step]["value"]


def test_deferral_value(w):
    one = w.db.execute("SELECT deferral(10000, 10, 0.07, 0.03), deferral(10000, 0, 0.07, 0.03), "
                       "deferral(10000, 10, 0.03, 0.05)").fetchone()
    assert one[0] == pytest.approx(10000 * (1 - (1.03 / 1.07) ** 10))
    assert one[1] == 0 and one[2] == 0


def test_a_copy_gives_the_same_review_and_never_changes_the_original(sample):
    before, twin = json.dumps(sample.summary(), default=str), sample.copy()
    assert json.dumps(twin.summary(), default=str) == before
    assert twin.quarters() == sample.quarters() and twin.unmatched() == sample.unmatched()
    pole = json.dumps(sample.pole("1187"), default=str)
    twin.record("1187", "circ", 30.5)
    twin.record("1187", "span", 180)
    twin.set_assumptions({"circ_loss_pct_year": 1, "position_m": 30})
    assert json.dumps(sample.summary(), default=str) == before and json.dumps(sample.pole("1187"), default=str) == pole


def test_no_pole_counts_twice(w):
    rows, poles = w.db.execute("SELECT count(*), count(DISTINCT pole_id) FROM ledger").fetchone()
    assert rows == poles
    orders = w.db.execute("SELECT count(order_id), count(DISTINCT order_id) FROM ledger").fetchone()
    assert orders[0] == orders[1]


def falls(w):
    bad = w.db.execute("""SELECT count(*) FROM ledger WHERE NOT (value_planned >= value_proven
        AND value_proven >= value_used AND value_used >= value_booked AND value_booked >= 0)""").fetchone()[0]
    v = w.summary()["values"]
    totals = [v[k]["value"] for k in ("agreed", "proven", "used", "booked")]
    return bad == 0 and totals == sorted(totals, reverse=True)


def test_value_never_rises_from_left_to_right(w):
    assert falls(w)
    w.stop_orders("River")
    assert falls(w)
    w.load_late(w.late_text())
    assert falls(w)
    w.set_assumptions({"discount_rate": 0.02, "cost_growth": 0.05})
    assert falls(w) and value(w, "proven") == 0


def test_a_count_needs_plan_proof_and_a_change_after_the_result(w):
    bad = w.db.execute("""SELECT count(*) FROM ledger WHERE used AND NOT (decision = 'keep' AND measured
        AND state IN ('cancelled', 'moved') AND changed_date >= result_date)""").fetchone()[0]
    assert bad == 0
    early = w.db.execute("""SELECT count(*) FROM ledger WHERE proven AND state IN ('cancelled', 'moved')
        AND changed_date < result_date""").fetchone()[0]
    assert early > 0
    spent = w.db.execute("SELECT count(*) FROM ledger WHERE spent_anyway AND used").fetchone()[0]
    assert spent == 0 and w.summary()["spent_anyway"]["poles"] > 0


def test_stopping_orders_raises_used_and_leaves_proven(w):
    before = w.summary()["values"]
    n = w.stop_orders("River")["stopped"]
    after = w.summary()["values"]
    assert after["used"]["poles"] == before["used"]["poles"] + n and n > 0
    assert after["proven"] == before["proven"]
    assert after["booked"] == before["booked"]


def test_late_export_changes_this_quarter_and_not_the_signed_ones(w):
    before, signed = w.summary()["values"], [q["signed"] for q in w.quarters()]
    changed = w.load_late(w.late_text())
    after = w.summary()["values"]
    assert len(changed["changed"]) == 40
    assert after["used"]["poles"] == before["used"]["poles"] - 40
    assert after["booked"]["poles"] < before["booked"]["poles"]
    assert after["proven"] == before["proven"]
    assert json.dumps([q["signed"] for q in w.quarters()], default=str) == json.dumps(signed, default=str)
    last = w.quarters()[-1]
    assert last["restated"]["used"]["value"] < 0 and "reopened" in " ".join(last["reasons"])


def test_late_export_keeps_orders_stopped_by_hand(w):
    n = w.stop_orders("River")["stopped"]
    before = w.summary()["values"]["used"]["poles"]
    w.load_late(w.late_text())
    assert n > 0 and w.summary()["values"]["used"]["poles"] == before - 40


def test_discount_rate_restates_but_does_not_rewrite(w):
    assert all(not q["reasons"] for q in w.quarters())
    signed = [q["signed"] for q in w.quarters()]
    w.set_assumptions({"discount_rate": 0.09})
    q = w.quarters()
    assert [x["signed"] for x in q] == signed
    assert all(x["restated"]["used"]["value"] > 0 and "7 % to 9 %" in x["reasons"][0] for x in q)


def test_signed_quarters_never_rise_from_left_to_right(w):
    for q in w.quarters():
        totals = [q["signed"][k]["value"] for k in ("agreed", "proven", "used", "booked")]
        assert totals == sorted(totals, reverse=True)


def test_match_rate_equals_the_known_truth(w):
    import csv
    truth = {r["order_id"]: r for r in csv.DictReader((DATA / "truth.csv").open())}
    found = {r["order_id"]: r for r in w.matches()}
    assert found.keys() == truth.keys()
    for order_id, t in truth.items():
        assert found[order_id]["how"] == t["expected"], order_id
        if found[order_id]["pole_id"]:
            assert found[order_id]["pole_id"] == t["pole_id"], order_id
