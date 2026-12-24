import itertools

from test_rules import SAMPLES

from designreview import roadmap
from designreview.design import parse

LIMITS = "limits: {p95_ms: 9000, monthly_usd: 9000, reviewer_hours_per_day: 100}\n"


def leaky(name, value):  # needs only caller_identity (4 weeks)
    return parse(f"name: {name}\nasks: buyer\nruns_per_day: 1\nvalue_per_month: {value}\nsteps:\n - {{id: s, read: line_items}}\n"
                 f" - {{id: m, model: small-us, from: [s]}}\n - {{id: o, reply: caller, from: [m]}}\n{LIMITS}")


def alone(name, value):  # needs bounded_undo (2 weeks) or approval (4 weeks)
    return parse(f"name: {name}\nasks: buyer\nruns_per_day: 1\nvalue_per_month: {value}\nsteps:\n - {{id: s, read: rate_card}}\n"
                 f" - {{id: m, model: small-us, from: [s]}}\n - {{id: b, act: change_bid, from: [m]}}\n{LIMITS}")


def test_short_job_goes_first_unless_the_long_one_is_worth_more_per_week():
    r = roadmap.build([leaky("A", 10000), alone("B", 10000)], {}, frozenset(), 26)
    assert [(s["use"], s["ends"]) for s in r["order"]] == [("bounded_undo", 2), ("caller_identity", 6)]
    assert [s["releases"] for s in r["order"]] == [["B"], ["A"]]
    r = roadmap.build([leaky("A", 30000), alone("B", 10000)], {}, frozenset(), 26)
    assert [s["use"] for s in r["order"]] == ["caller_identity", "bounded_undo"]


def test_value_by_hand():
    r = roadmap.build([alone("B", 13000)], {}, frozenset(), 26)
    assert abs(r["value_usd"] - 13000 * 12 / 52 * 24) < 1  # live from week 2 of 26, less a dollar of model cost


def test_what_releases_nothing_is_not_built():
    r = roadmap.build([alone("B", 13000)], {}, frozenset(), 26)
    assert [s["use"] for s in r["order"]] == ["bounded_undo"]
    assert "approval" in {s["use"] for s in r["skip"]}
    r = roadmap.build([alone("B", 13000)], {"bounded_undo": 30}, frozenset(), 26)
    assert [s["use"] for s in r["order"]] == ["approval"]


def test_already_built_costs_no_time():
    r = roadmap.build([leaky("A", 10000)], {}, frozenset({"caller_identity"}), 26)
    assert r["order"] == [] and r["live_now"] == ["A"]


def test_best_order_beats_every_other_order_on_the_samples():
    names = ("media-planner", "deal-curator", "frequency-cap-tuner", "measurement-explainer", "creative-reviewer")
    designs = [parse(SAMPLES[n]) for n in names]
    table = roadmap.rates_table(designs)
    r = roadmap.build(designs, {}, frozenset(), 52)
    uses = [s["use"] for s in r["order"]]
    for other in itertools.permutations(uses):
        assert roadmap.value_of(table, list(other), {}, frozenset(), 52) <= r["value_usd"] + 0.01
    assert r["popular_usd"] < r["value_usd"]


def test_no_other_order_earns_more():
    import itertools
    import random
    from pathlib import Path

    from designreview import catalogue, roadmap
    from designreview.design import parse
    texts = [p.read_text() for p in sorted((Path(catalogue.__file__).parent / "samples").glob("*.yaml"))]
    rng = random.Random(5)
    for _ in range(12):
        designs = [parse(t) for t in rng.sample(texts, 3)]
        for d in designs:
            d.value_per_month = rng.choice([0, 9000, 40000, 120000])
        weeks = {u: rng.choice([1, 2, 5, 12]) for u in catalogue.CONTROLS}
        table = roadmap.rates_table(designs)
        useful = sorted(set().union(*(s for t in table for s in t)))
        horizon = rng.choice([8, 26, 52])
        best = max(roadmap.value_of(table, order, weeks, frozenset(), horizon)
                   for n in range(min(len(useful), 6) + 1) for order in itertools.permutations(useful, n))
        got = roadmap.build(designs, weeks, frozenset(), horizon, table)["value_usd"]
        assert got >= best - 0.05
