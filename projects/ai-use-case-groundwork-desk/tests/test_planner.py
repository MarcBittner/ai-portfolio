"""Every expected number here was worked out by hand. Value = monthly x 12 x (52 - finish week) / 52 + contract."""
import itertools
import random

from groundwork.model import Workbook, problems
from groundwork.planner import Desk, plan


def book(requests, groundwork=(), team=(("DE", 1), ("ML", 1)), agreements=(), **settings):
    return Workbook.model_validate({
        "team": [{"role": r, "people": n, "weekly_cost": 10} for r, n in team],
        "groundwork": [dict(zip(("id", "role", "weeks", "after"), g), name=g[0]) | (g[4] if len(g) > 4 else {})
                       for g in groundwork],
        "requests": [{"id": i, "name": i, "monthly_value": v, "groundwork": list(g),
                      "build": [{"role": "ML", "weeks": w}]} | extra for i, v, g, w, extra in requests],
        "agreements": [{"id": k, "name": k, "answers": a} for k, a in agreements], "settings": settings})


def by_id(p):
    return {r["id"]: r for r in p["requests"]}


SHARED = {"groundwork": [("G9", "DE", 8, []), ("G1", "DE", 4, [])], "horizon": 12}
THREE = [("B", 100, ["G9"], 4, {}), ("C", 70, ["G1"], 3, {}), ("D", 70, ["G1"], 3, {})]


def test_one_request_waits_for_its_groundwork():
    p = plan(book([("A", 1000, ["G1"], 3, {})], [("G1", "DE", 4, [])], horizon=10))
    a = by_id(p)["A"]
    assert (a["verdict"], a["finish"]) == ("promise", 7)
    assert p["value"] == round(1000 * 12 * 45 / 52)


def test_two_small_requests_that_share_groundwork_beat_the_biggest_one():
    # B alone: 8 + 4 = week 12. C and D share G1: weeks 7 and 10. One data engineer cannot do both.
    p = plan(book(THREE, **SHARED))
    r = by_id(p)
    assert {k for k in r if r[k]["verdict"] == "promise"} == {"C", "D"}
    assert sorted(r[k]["finish"] for k in "CD") == [7, 10]
    assert p["value"] == round(70 * 12 * (45 + 42) / 52) == 1405
    assert r["B"]["verdict"] == "displaced"
    assert r["B"]["cost"] == round((70 * 12 * 87 - 100 * 12 * 40) / 52) == 482
    assert sorted(r["B"]["drops"]) == ["C", "D"]
    # Biggest first: G9 0-8, B 8-12. G1 only starts at 8, so C and D miss week 12.
    assert p["baseline"]["finished"] == ["B"]
    assert p["baseline"]["value"] == round(100 * 12 * 40 / 52)


def test_pinning_the_biggest_request_shows_what_it_costs():
    three = [(i, v, g, w, {"choice": "pin"} if i == "B" else {}) for i, v, g, w, _ in THREE]
    p = plan(book(three, **SHARED))
    r = by_id(p)
    assert r["B"]["verdict"] == "promise" and r["B"]["finish"] == 12
    assert r["C"]["verdict"] == r["D"]["verdict"] == "displaced"
    assert p["advice_value"] - p["value"] == 482


def test_an_extra_person_is_worth_only_what_it_unlocks():
    levers = {x["key"]: x for x in plan(book(THREE, **SHARED))["levers"]}
    # Second data engineer: C ends 7, B ends 12, D no longer fits: 12 x (70 x 45 + 100 x 40) - 73,080 = 12,720 / 52.
    assert levers["role:DE"]["gain"] == round(12720 / 52) == 245
    # Second ML engineer: only D moves, from week 10 to 7.
    assert levers["role:ML"]["gain"] == round(70 * 12 * 3 / 52) == 48
    assert levers["role:DE"]["net"] == 245 - 10 * 12


def test_an_approval_wait_can_make_the_date_impossible_for_any_team():
    need = {"data": [{"agreement": "claims", "use": "train"}]}
    deal = [("claims", {"train": {"status": "approval", "weeks": 8}})]
    late = by_id(plan(book([("A", 10, [], 3, need)], agreements=deal, horizon=10)))["A"]
    assert (late["verdict"], late["earliest"]) == ("too_late", 11)
    assert by_id(plan(book([("A", 10, [], 3, need)], agreements=deal, horizon=11)))["A"]["finish"] == 11


def test_silence_in_an_agreement_costs_a_full_amendment():
    need = {"data": [{"agreement": "claims", "use": "train"}]}
    wb = book([("A", 10, [], 3, need)], agreements=[("claims", {})], amendment_weeks=12)
    assert by_id(plan(wb))["A"]["finish"] == 15
    no_date = [("claims", {"train": {"status": "approval"}})]
    assert by_id(plan(book([("A", 10, [], 3, need)], agreements=no_date)))["A"]["finish"] == 15


def test_a_prohibited_use_blocks_even_a_pinned_request():
    need = {"data": [{"agreement": "calls", "use": "hosted"}], "choice": "pin"}
    p = plan(book([("A", 10, [], 3, need), ("B", 10, [], 3, {})],
                  agreements=[("calls", {"hosted": {"status": "prohibited"}})]))
    assert by_id(p)["A"]["verdict"] == "blocked"
    assert "A" in p["pin_conflict"]
    assert by_id(p)["B"]["verdict"] == "promise"


def test_pins_that_cannot_all_be_met_are_named_and_the_advice_still_stands():
    three = [(i, v, g, w, {"choice": "pin"}) for i, v, g, w, _ in THREE]
    p = plan(book(three, **SHARED))
    assert "B" in p["pin_conflict"] and "C" in p["pin_conflict"]
    assert p["value"] == 1405


def test_a_promise_that_breaks_when_work_runs_over_is_marked():
    # 4 and 3 weeks become 5 and 4: week 9.
    def firm(horizon):
        return by_id(plan(book([("A", 10, ["G1"], 3, {})], [("G1", "DE", 4, [])], horizon=horizon)))["A"]["firm"]

    assert firm(9) and not firm(8)


def test_a_cautious_plan_only_promises_what_survives_the_overrun():
    def verdict(horizon):
        wb = book([("A", 10, ["G1"], 3, {})], [("G1", "DE", 4, [])], horizon=horizon, cautious=True)
        return by_id(plan(wb))["A"]

    assert verdict(9)["finish"] == 9 and verdict(9)["firm"]
    assert verdict(8)["verdict"] == "too_late"


def test_work_in_progress_that_no_promise_needs_is_priced():
    ground = [("G1", "DE", 4, []), ("S", "DE", 5, [], {"in_progress": True})]
    p = plan(book([("A", 1000, ["G1"], 3, {})], ground, horizon=10))
    assert p["in_progress"] == [{"id": "S", "name": "S", "role": "DE", "weeks": 5, "keep": False,
                                 "needed": False, "cost": round(1000 * 12 * 45 / 52), "drops": ["A"], "slips": []}]
    ground[1][4]["keep"] = True
    kept = plan(book([("A", 1000, ["G1"], 3, {})], ground, horizon=10))
    assert kept["value"] == 0 and by_id(kept)["A"]["verdict"] == "too_big"


def test_a_care_decision_adds_a_clinician_review():
    wb = book([("A", 10, [], 3, {"care_decision": True})], team=(("ML", 1), ("RN", 1)), review_role="RN")
    assert by_id(plan(wb))["A"]["finish"] == 5


def test_an_empty_role_is_named():
    a = by_id(plan(book([("A", 10, [], 3, {})], team=(("ML", 0),))))["A"]
    assert a["verdict"] == "no_people" and "ML" in a["why"]


def test_bad_references_and_circles_are_reported():
    wb = book([("A", 10, ["G7"], 3, {})], [("G1", "DE", 1, ["G2"]), ("G2", "DE", 1, ["G1"]), ("G3", "XX", 1, [])])
    text = " ".join(problems(wb))
    assert "G7" in text and "circle" in text and "XX" in text


def test_search_matches_trying_every_order():
    rng = random.Random(7)
    for _ in range(60):
        ground = [(f"G{i}", rng.choice(["DE", "ML"]), rng.randint(1, 5),
                   [f"G{j}" for j in range(i) if rng.random() < 0.3]) for i in range(5)]
        reqs = [(f"R{i}", rng.randint(1, 90), rng.sample([g[0] for g in ground], rng.randint(0, 3)),
                 rng.randint(1, 5), {}) for i in range(5)]
        desk = Desk(book(reqs, ground, horizon=rng.randint(8, 16)))
        brute = 0
        for n in range(6):
            for order in itertools.permutations(desk.requests, n):
                ends = desk.replay(order)
                if all(e is not None and e <= desk.deadline(i) for i, e in ends.items()):
                    brute = max(brute, sum(desk.worth(i, e) for i, e in ends.items()))
        assert desk.solve().units == brute


def test_schedule_never_double_books_or_starts_early():
    p = plan(book(THREE, team=(("DE", 2), ("ML", 1)), **SHARED))
    lanes = {}
    for j in p["schedule"]:
        lanes.setdefault((j["role"], j["person"]), []).append((j["start"], j["end"]))
    for spans in lanes.values():
        spans.sort()
        assert all(a[1] <= b[0] for a, b in itertools.pairwise(spans))
