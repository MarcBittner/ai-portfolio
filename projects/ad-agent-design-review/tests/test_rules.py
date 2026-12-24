"""Cases worked out by hand. The arithmetic is written next to each expected number."""
import random
from pathlib import Path

import pytest

from designreview import catalogue, flow, plan, replay
from designreview.design import DesignError, edit, parse

SAMPLES = {p.stem[2:]: p.read_text() for p in sorted((Path(catalogue.__file__).parent / "samples").glob("*.yaml"))}


def sample(name, **changes):
    text = SAMPLES[name]
    for old, new in changes.pop("swap", {}).items():
        assert old in text
        text = text.replace(old, new)
    return parse(text)


def keys(design, placed=None):
    return {(f.rule, f.origin, f.sink) for f in flow.findings(design, design.placed if placed is None else placed)}


def test_troubleshooter_has_exactly_these_open_paths():
    assert keys(sample("campaign-troubleshooter")) == {
        ("leak", "settings", "answer"),    # one table for all buyers, read with the agent's own rights
        ("leak", "losses", "answer"),      # floor price and winning bid
        ("leak", "history", "answer"),     # another buyer's session, remembered
        ("steer", "creative", "rebudget"),
        ("steer", "history", "rebudget"),  # another buyer's words, remembered
        ("alone", "diagnose", "rebudget"),
    }


def test_a_scan_and_a_prompt_rule_close_nothing():
    d = sample("campaign-troubleshooter")
    assert {w["use"] for w in d.weak} == {"output_scan", "prompt_rule"}
    assert keys(d) == keys(sample("campaign-troubleshooter", swap={"  - {at: answer, use: output_scan}\n": ""}))


def test_metrics_by_hand():
    d = sample("campaign-troubleshooter")
    m = flow.metrics(d, frozenset())
    assert m.p95_ms == 350 + 2200 + 200
    assert m.monthly_usd == pytest.approx((9000 * 3 + 700 * 15) / 1e6 * 4000 * 30)  # 4,500
    assert m.reviewer_hours_per_day == 0
    m = flow.metrics(d, frozenset({("rebudget", "approval")}))
    assert m.reviewer_hours_per_day == pytest.approx(4000 * 0.3 * 1.5 / 60)  # 30
    m = flow.metrics(d, frozenset({("creative", "typed_reader")}))
    assert m.p95_ms == 300 + 900 + 2200 + 200
    assert m.monthly_usd == pytest.approx(4500 + (2000 * 0.8 + 100 * 4) / 1e6 * 1.1 * 120000)  # + 264


def test_cheapest_fix_by_hand():
    d = sample("campaign-troubleshooter")
    best = plan.solve(d)
    assert best.placed == {("settings", "caller_identity"), ("losses", "reason_codes"), ("history", "caller_memory"),
                           ("creative", "typed_reader"), ("rebudget", "bounded_undo")}
    # 4+3+2+3+2 weeks to build and 5 x 0.5 to attach, at 6,000; 12 months of 264
    assert best.first_year_usd == pytest.approx(16.5 * 6000 + 12 * 264)
    assert not flow.findings(d, best.placed)


def test_reviewers_and_speed_trade_places():
    d = sample("campaign-troubleshooter", swap={"p95_ms: 4000": "p95_ms: 3000", "reviewer_hours_per_day: 8": "reviewer_hours_per_day: 30",
                                                  "monthly_usd: 9000": "monthly_usd: 70000"})
    best = plan.solve(d)
    assert ("rebudget", "approval") in best.placed and ("creative", "typed_reader") not in best.placed


def test_nothing_fits_and_the_nearest_limits_are_named():
    d = sample("campaign-troubleshooter", swap={"p95_ms: 4000": "p95_ms: 3000"})
    assert plan.solve(d) is None
    near = {n["limit"]: n["needs"] for n in plan.nearest(d)}
    # Without reviewers the typed reader is needed: 300+900+2200+200, and undo adds 30.
    assert near["p95_ms"] == 3630
    # Thirty hours of approval also cost 58,500 a month, so lifting hours alone does not help.
    assert "reviewer_hours_per_day" not in near


def test_a_control_already_on_the_platform_changes_the_cheapest_fix():
    d = sample("creative-reviewer")
    assert ("status", "approval") not in plan.solve(d).placed  # 2,500 x 1.5 min = 62.5 hours, limit 12
    e = sample("media-planner")
    first = plan.solve(e)
    assert first.placed == {("campaigns", "caller_identity"), ("brand_site", "fixed_choices"), ("book", "approval")}
    built = plan.solve(e, built=frozenset({"approval"}))
    assert first.first_year_usd - built.first_year_usd == pytest.approx(4 * 6000)


def test_failover_out_of_region_is_found_and_locked():
    d = sample("frequency-cap-tuner")
    assert ("region", "exposures", "tune") in keys(d)
    assert ("tune", "region_lock") in plan.solve(d).placed
    inside = sample("frequency-cap-tuner", swap={"fallback: large-global": "fallback: small-eu"})
    assert not any(k[0] == "region" for k in keys(inside))


def test_grouping_households_closes_leak_and_region_at_once():
    d = sample("measurement-explainer")
    assert keys(d) == {("leak", "exposures", "answer"), ("region", "exposures", "explain")}
    assert plan.solve(d).placed == {("exposures", "cohorts")}


def test_clean_design_needs_nothing():
    d = sample("ad-ops-handbook")
    assert keys(d) == set() and plan.solve(d).placed == set()


def test_a_path_no_control_can_close_says_so():
    text = SAMPLES["campaign-troubleshooter"].replace("read: bid_losses, must_have: true",
                                                      "read: raw_bids, holds: [publisher], must_have: true")
    d = parse(text)
    assert plan.solve(d) is None
    assert [f.origin for f in plan.unclosable(d)] == ["losses"]
    assert plan.solve(parse(text.replace("must_have: true", "must_have: true, codes: [TOO_LOW, OK]"))) is not None


def test_a_dear_control_already_in_the_design_is_swapped_out():
    text = SAMPLES["campaign-troubleshooter"].replace("  - {at: answer, use: output_scan}", "  - {at: rebudget, use: approval}")
    d = parse(text)
    advice = plan.advise(d)
    assert advice["removes"] == [{"at": "rebudget", "use": "approval"}]


def test_own_text_is_not_foreign_but_another_buyers_is():
    base = ("name: x\nasks: buyer\nsteps:\n - {id: n, read: notes, holds: [%s], text_by: buyer}\n"
            " - {id: m, model: small-us, from: [n]}\n - {id: b, act: change_bid, from: [m]}\n")
    assert ("steer", "n", "b") not in keys(parse(base % "buyer"))
    assert ("steer", "n", "b") in keys(parse(base % "buyer, other_buyers"))


@pytest.mark.parametrize("text,words", [
    ("", "empty"), ("a: [", "YAML"), ("- 1", "steps"), ("name: x\nsteps: []", "steps"),
    ("name: x\nsteps:\n - {id: a, read: line_items}\n - {id: a, read: rate_card}", "twice"),
    ("name: x\nsteps:\n - {id: a, model: large-us, from: [zz]}", "zz"),
    ("name: x\nsteps:\n - {id: a, model: huge, from: []}", "huge"),
    ("name: x\nsteps:\n - {id: a, model: large-us, from: [b]}\n - {id: b, model: large-us, from: [a]}", "loop"),
    ("name: x\nsteps:\n - {id: a, read: line_items, act: change_bid}", "one of"),
    ("name: x\nruns_per_day: lots\nsteps:\n - {id: a, read: line_items}", "runs_per_day"),
    ("name: x\nruns_per_day: .nan\nsteps:\n - {id: a, read: line_items}", "runs_per_day"),
    ("name: x\nsteps: &a\n - *a", "anchor"),
    ("name: x\nsteps:\n - {id: a, read: line_items, holds: [secrets]}", "secrets"),
    ("name: x\nsteps:\n - {id: a, model: large-us, from: 5}", "from"),
    ("name: x\nsteps:\n - {id: a, read: [1]}", "read"),
    ("x" * 30001, "long"),
])
def test_bad_designs_are_refused_in_words(text, words):
    with pytest.raises(DesignError) as e:
        parse(text)
    assert words in " ".join(e.value.problems)


def test_refusals_carry_no_parser_words_and_no_exponents():
    for text in ("a: [", "name: x\nsteps:\n - {id: a, read: line_items}\nlimits: {p95_ms: 99999999999}"):
        with pytest.raises(DesignError) as e:
            parse(text)
        assert not {"<", "node", "e+"} & {w for w in ("<", "node", "e+") if w in str(e.value)}, str(e.value)


def test_unknown_names_are_the_worst_case():
    d = parse("name: x\nasks: buyer\nsteps:\n - {id: a, read: crm_dump}\n - {id: m, model: small-us, from: [a]}\n"
              " - {id: z, act: do_things, from: [m]}\n")
    assert {k[0] for k in keys(d)} == {"leak", "steer", "alone", "region"} - {"region"}
    assert len(d.unknown) == 2


def test_edit_keeps_the_rest_of_the_file():
    text = SAMPLES["campaign-troubleshooter"]
    new = edit(text, controls=[("losses", "reason_codes")], limits={"p95_ms": 5000})
    d = parse(new)
    assert d.placed == {("losses", "reason_codes")} and d.limits["p95_ms"] == 5000
    assert d.limits["monthly_usd"] == 9000 and "# who talks to it" in new
    assert edit(new, controls=[("losses", "reason_codes")]) == edit(edit(new), controls=[("losses", "reason_codes")])


# The replay runs text through the design. It shares no rule with the path finder.

def breaches(design, placed):
    return {b for b in replay.run(design, placed)["breaches"]}


@pytest.mark.parametrize("name", SAMPLES)
def test_replay_breaks_the_design_and_the_fix_stops_it(name):
    d = parse(SAMPLES[name])
    assert breaches(d, d.placed) == flow.outcomes(d, d.placed)
    assert breaches(d, plan.solve(d).placed) == set()


def random_design(rng):
    reads = list(catalogue.READS)
    asks = rng.choice(["buyer", "publisher", "staff"])
    steps, pool = [], []
    for i in range(rng.randint(1, 4)):
        steps.append({"id": f"r{i}", "read": rng.choice(reads), "must_have": rng.random() < .3})
        if rng.random() < .15:
            steps[-1] |= {"read": "own_thing", "holds": rng.sample(catalogue.LABELS, 2),
                          "text_by": rng.choice(["platform", "buyer", "publisher", "outside"])}
        pool.append(f"r{i}")
    if rng.random() < .5:
        steps.append({"id": "mem", "memory": rng.choice(["shared", "caller"]), "from": ["m0"]})
        pool.append("mem")
    for i in range(rng.randint(1, 3)):
        size = rng.choice(["large", "small"])
        steps.append({"id": f"m{i}", "model": f"{size}-{rng.choice(['global', 'us', 'eu'])}",
                      "from": rng.sample(pool, rng.randint(1, len(pool)))})
        if rng.random() < .4:
            steps[-1]["fallback"] = f"{size}-{rng.choice(['global', 'us', 'eu'])}"
        pool.append(f"m{i}")
        if rng.random() < .3:
            steps.append({"id": f"w{i}", "read": "web_page", "from": [f"m{i}"]})
            pool.append(f"w{i}")
    for i in range(rng.randint(1, 2)):
        steps.append({"id": f"a{i}", "act": rng.choice([*catalogue.ACTS, "mystery"]), "from": [rng.choice(pool)]})
    steps.append({"id": "out", "reply": "caller", "from": [rng.choice(pool)]})
    return {"name": "r", "asks": asks, "data_region": rng.choice(["us", "eu"]), "steps": steps,
            "limits": {"p95_ms": 60000, "monthly_usd": 1e9, "reviewer_hours_per_day": 1e6}}


def test_path_finder_and_replay_agree_on_random_designs():
    import yaml
    rng, seen = random.Random(19), set()
    for _ in range(600):
        d = parse(yaml.safe_dump(random_design(rng), sort_keys=False))
        offers = flow.offers(d)
        placed = frozenset(rng.sample(offers, rng.randint(0, len(offers))))
        found = flow.outcomes(d, placed)
        assert breaches(d, placed) == found, yaml.safe_dump([s.raw for s in d.steps.values()]) + str(sorted(placed))
        seen |= {(k[0], bool(placed)) for k in found}
    assert {k[0] for k in seen} == {"leak", "steer", "alone", "region"}


def test_solver_matches_trying_every_combination():
    import itertools

    import yaml
    rng, checked = random.Random(7), 0
    while checked < 60:
        d = parse(yaml.safe_dump(random_design(rng), sort_keys=False))
        d.limits.update(p95_ms=rng.choice([3000, 5000, 60000]), reviewer_hours_per_day=rng.choice([0, 3, 100]))
        offers = flow.offers(d)
        if not flow.findings(d, frozenset()) or len(offers) > 9:
            continue
        checked += 1
        costs = [plan.cost(d, frozenset(c)) for n in range(len(offers) + 1) for c in itertools.combinations(offers, n)
                 if not flow.findings(d, frozenset(c)) and not flow.over(d, frozenset(c))]
        got = plan.solve(d)
        assert (got.first_year_usd if got else None) == (pytest.approx(min(costs)) if costs else None)


def test_two_limits_that_must_move_together_are_named():
    # 500 calls x 1.5 min = 12.5 hours a day, and 12.5 x 30 x 65 = 24,375 a month: both limits are too low.
    d = parse("name: x\nasks: staff\nruns_per_day: 500\nsteps:\n - {id: r, read: rate_card}\n"
              " - {id: m, model: small-us, from: [r]}\n - {id: b, act: book_plan, from: [m]}\n"
              "limits: {p95_ms: 6000, monthly_usd: 10000, reviewer_hours_per_day: 8}\n")
    advice = plan.advise(d)
    assert advice["state"] == "limits" and advice["nearest"] == []
    assert set(advice["together"]["needs"]) == {"monthly_usd", "reviewer_hours_per_day"}
    assert advice["together"]["needs"]["reviewer_hours_per_day"] == 12.5


def test_twenty_four_steps_are_read_and_one_more_is_refused():
    def text(n):
        return "name: x\nsteps:\n" + "".join(f" - {{id: r{i}, read: rate_card}}\n" for i in range(n))
    assert len(parse(text(24)).steps) == 24
    with pytest.raises(DesignError, match="At most 24 steps"):
        parse(text(25))
