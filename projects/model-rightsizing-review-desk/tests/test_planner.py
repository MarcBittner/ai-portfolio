import copy
import itertools
import json
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from rightsizing import report
from rightsizing.planner import Desk, usage
from rightsizing.schema import Review

SAMPLE = json.loads((Path(__file__).parents[1] / "src/rightsizing/sample.json").read_text())


def data(**limits):
    d = copy.deepcopy(SAMPLE)
    d["limits"].update(limits)
    return d


def product(d, pid):
    return next(p for p in d["products"] if p["id"] == pid)


def advice(d, pid):
    return next(a for a in report.build(Review(**d))["advice"] if a["id"] == pid)


def brute(desk):
    best = None
    cap = desk.capacity()
    for combo in itertools.product(*desk.options.values()):
        if all(sum(usage(o, n) for o in combo) <= c for n, c in cap.items()):
            cost = sum(o.cost for o in combo)
            best = cost if best is None else min(best, cost)
    return best


@pytest.mark.parametrize("seed", range(6))
def test_the_plan_is_the_cheapest_of_every_combination(seed):
    rng, d = random.Random(seed), data()
    for p in d["products"]:
        p["traffic"]["peak_rps"] = round(p["traffic"]["peak_rps"] * rng.uniform(0.5, 1.6), 2)
    d["products"] = rng.sample(d["products"], 6)
    d["gpus"][0]["nodes"] = rng.randint(2, 7)
    d["limits"] = {"review_hours": rng.randint(0, 120), "outside_spend": rng.randint(0, 30_000)}
    desk = Desk(Review(**d))
    best = desk.solve(tidy=True)
    assert (best.cost if best else None) == brute(desk)
    if best:
        assert all(sum(usage(o, n) for o in best.options) <= c for n, c in desk.capacity().items())


def test_a_worked_plan():
    """Card disputes needs 20 H100 as it is, 16 after 2 h of review, 10 after 20 h."""
    d = data(review_hours=20, outside_spend=0)
    d["gpus"][0]["nodes"], d["products"] = 2, [product(d, "card-disputes")]
    a = advice(d, "card-disputes")
    assert (a["gpus"], a["hours"]) == (16, 2)  # the least review that fits 16 GPUs
    d["gpus"][0].update(nodes=1, per_node=12)
    a = advice(d, "card-disputes")
    assert (a["gpus"], a["hours"]) == (10, 20)
    d["limits"]["review_hours"] = 19
    assert report.build(Review(**d))["problem"]
    d["gpus"][0].update(nodes=2, per_node=8)
    a = advice(d, "card-disputes")
    assert (a["gpus"], a["hours"]) == (16, 2)


def test_no_plan_names_the_smallest_change_to_each_limit():
    d = data(review_hours=0, outside_spend=0)
    d["gpus"][0]["nodes"], d["products"] = 2, [product(d, "card-disputes")]
    r = report.build(Review(**d))
    # 20 GPUs without any review; 2 h for the cache at 16 GPUs; renting 20 GPUs x $5.50 x 168 h = $18,480
    assert r["problem"]["cures"] == ["20 H100 in place of 16 H100",
                                     "2 review hours in place of 0 review hours",
                                     "$18,480 outside spend in place of $0 outside spend"]


def test_overall_score_hides_the_group_that_got_worse():
    desk = Desk(Review(**data()))
    four_bit = desk.assessed["card-disputes"][3]
    verdicts = {c["name"]: c["verdict"] for c in four_bit.checks}
    assert verdicts["All cases"] == "holds" and verdicts["Spanish"] == "worse"
    assert four_bit.status == "worse" and all(o.setup != 3 for o in desk.options["card-disputes"])


def test_an_unproven_saving_never_counts_until_its_test_passes():
    d = data()
    before = report.build(Review(**d))
    assert not any(a["status"] in ("unclear", "untested", "worse") for a in before["advice"])
    promised = {(t["product"], t["setup"]): t["worth"] for t in before["tests_next"]}[("code-helper", 1)]
    for r in product(d, "code-helper")["results"][:2]:
        long = r["groups"][1]
        long["passed"], long["total"] = long["passed"] * 2, long["total"] * 2
    after = report.build(Review(**d))
    assert promised > 0 and before["plans"][2]["cost"] - after["plans"][2]["cost"] == promised


def test_a_held_choice_is_kept_until_a_test_breaks_it():
    d = data()
    p = product(d, "card-disputes")
    p["hold"] = "core-70b/fp8/H100/8000/cache:reserved"
    assert advice(d, "card-disputes")["held"]
    p["results"][1]["groups"][2]["passed"] = 580  # Spanish falls to 82.9%
    r = report.build(Review(**d))
    a = next(a for a in r["advice"] if a["id"] == "card-disputes")
    assert not a["held"] and "8-bit" not in a["choice"]
    assert "Spanish" in r["released"][0]["text"]


def test_customer_data_never_goes_outside():
    d = data()
    product(d, "code-helper")["data"] = "customer"
    desk = Desk(Review(**d))
    assert desk.assessed["code-helper"][2].status == "not allowed"
    assert not any(o.place == "outside" for o in desk.options["code-helper"])


def test_more_review_hours_start_a_launch_and_the_worth_is_the_difference():
    r = report.build(Review(**data()))
    worth = next(w["worth"] for w in r["worth"] if w["label"] == "24 more review hours")
    more = report.build(Review(**data(review_hours=SAMPLE["limits"]["review_hours"] + 24)))
    assert worth > 0 and r["plans"][2]["cost"] - more["plans"][2]["cost"] == worth
    assert more["plans"][2]["started"] == r["plans"][2]["started"] + 1


def test_losing_two_nodes_still_gives_a_plan_or_says_what_is_missing():
    d = data()
    d["gpus"][0]["nodes"] -= 2
    r = report.build(Review(**d))
    assert r["problem"] or r["plans"][2]["gpus"][0]["used"] <= 32


def test_a_live_product_without_any_proof_is_named():
    d = data()
    product(d, "fraud-alerts")["results"] = []
    r = report.build(Review(**d))
    assert "Unusual charge explainer" in r["problem"]["text"] and r["advice"] == []


def test_consequences_name_who_else_moves():
    rows = report.consequences(Review(**data()), "hardship")
    wait = next(r for r in rows if r["option"] == "wait")
    assert wait["extra"] > 0 and wait["others"]
    assert min(r["extra"] for r in rows if r["fits"]) == 0


def test_plans_made_at_the_same_time_do_not_mix():
    hours = [0, 24, 64, 88, 130] * 4
    alone = [report.build(Review(**data(review_hours=h))) for h in hours[:5]] * 4
    with ThreadPoolExecutor(8) as pool:
        together = list(pool.map(lambda h: report.build(Review(**data(review_hours=h))), hours))
    assert together == alone


def test_the_record_carries_the_decision_and_changes_with_the_input():
    text = report.record(Review(**data()))
    assert "Spanish: 90.0% to 82.9%" in text and "Reviewer and date:" in text
    assert text.splitlines()[2] != report.record(Review(**data(review_hours=65))).splitlines()[2]


def test_the_record_shows_the_proof_behind_each_choice():
    text = report.record(Review(**data())).split("## Proof behind each choice")[1].split("\n## ")[0]
    # Call center answer search moves to the 32B model: 1,450 of 1,600 short questions against 1,456 before
    assert "Short questions 91.0% to 90.6% on 1,600 cases" in text and "of 3 allowed" in text
    assert text.count("\n- ") == 6  # every product that serves; the two launches that wait have none


def test_the_numbers_the_readme_walks_through():
    d = data()
    plans = report.build(Review(**d))["plans"]
    assert plans[0]["gpus"][0]["used"] == 126 and plans[1]["gpus"][0]["used"] == 37
    statuses = [r["status"] for r in plans[1]["rows"]]
    assert [statuses.count(s) for s in ("worse", "unclear", "sign-off")] == [2, 2, 4]
    assert plans[2]["cost"] == 37_544  # rent 6 x $5.50 x 168 h = $5,544; two launches wait, $23,000 + $9,000
    product(d, "card-disputes")["hold"] = "core-70b/fp8/H100/8000/cache:reserved"
    assert report.build(Review(**d))["plans"][2]["cost"] == 40_316
    d["limits"]["review_hours"] = 96
    r = report.build(Review(**d))
    assert r["plans"][2]["cost"] == 20_088
    assert next(a for a in r["advice"] if a["id"] == "loan-documents")["action"] == "Start"
