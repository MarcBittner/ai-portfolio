"""Cases worked out by hand on four calls and two fields.

Settings: 1 rep, 4 calls a day, 1 working day, so a month is exactly the four calls.
One reading: 1,000,000 tokens in. Small costs $1 a reading, large $10. Answers are free unless a test says so.
A rep costs $3,600 an hour, so one second is one dollar. Type 30 s, confirm 5 s, fix 300 s.
"""
import pytest

from callrollout import plan as p

S = p.Settings(reps=1, calls_per_day=4, work_days=1, budget=1000, call_tokens=1_000_000, prompt_tokens=0,
               answer_tokens=0, small_in=1, small_out=0, large_in=10, large_out=0, rep_hourly=3600,
               type_s=30, confirm_s=5, fix_s=300)
STRICT = {"a": 10, "b": 10}


def src(a, b):
    return {"a": list(a), "b": list(b)}


SOURCES = {"hand": src("MMMM", "MMMM"), "rules": src("RRMM", "MMMM"),
           "small": src("RRRR", "RRRW"), "large": src("RRRR", "RRRR")}


def solve(settings=S, limits=STRICT, pins=None, sources=SOURCES):
    return p.solve(sources, settings, limits, pins or {})


def option(out, field, name):
    return next(o for o in out["fields"][field]["options"] if o["option"] == name)


def test_the_call_is_paid_for_once_however_many_fields_are_read():
    both = solve(pins={"a": "large", "b": "large"})
    one = solve(pins={"a": "hand", "b": "large"})
    assert both["bill"] == one["bill"] == 40


def test_rules_first_pays_only_for_calls_where_a_rule_found_nothing():
    assert solve(pins={"a": "rules+large", "b": "hand"})["bill"] == 20
    # b is read on all four calls anyway, so the two gaps of a ride along
    assert solve(pins={"a": "rules+large", "b": "large"})["bill"] == 40
    assert solve(pins={"a": "rules+large", "b": "small"})["bill"] == 24


def test_answers_are_paid_per_question_on_top_of_the_reading():
    s = S.model_copy(update={"answer_tokens": 500_000, "large_out": 4})
    # reading 4 x $10, answers 4 for b and 2 for the gaps of a, each half a million tokens at $4
    assert solve(s, pins={"a": "rules+large", "b": "large"})["bill"] == 40 + 6 * 2


def test_escalation_pays_the_large_model_only_for_what_the_small_one_left_open():
    gaps = {**SOURCES, "small": src("RRMR", "RRRE")}
    out = solve(sources=gaps, pins={"a": "small+large", "b": "hand"})
    assert out["reads"] == {"small": 4, "large": 1} and out["bill"] == 4 + 10
    # three parts: rules settle two calls, small one of the other two, large the last
    out = solve(sources=gaps, pins={"a": "rules+small+large", "b": "hand"})
    assert out["reads"] == {"small": 2, "large": 1} and out["bill"] == 2 + 10
    # an empty answer that is right still costs a second reading: nobody knows it is right
    assert solve(sources=gaps, pins={"a": "hand", "b": "small+large"})["bill"] == 4 + 10


def test_rep_seconds_by_hand():
    out = solve()
    assert option(out, "a", "hand")["seconds"] == 4 * 30
    # two right answers to confirm, two gaps to type
    assert option(out, "a", "rules")["seconds"] == 2 * 5 + 2 * 30
    # four to confirm, the wrong one is typed again
    assert option(out, "b", "small")["seconds"] == 4 * 5 + 30


def test_best_plan_by_hand():
    # a: hand 120, rules 70, small 20 (+4 reading). b: hand 120, small 50, large 20 (+40 reading)
    # small+small = 70 + 4 = 74; large+large = 40 + 40 = 80; small+large = 40 + 44 = 84.
    # Rules first on a ties at 74, since b has the small model read all four calls. A tie goes to fewer parts.
    out = solve()
    assert (out["fields"]["a"]["chosen"], out["fields"]["b"]["chosen"], out["total"]) == ("small", "small", 74)


def test_a_smaller_budget_changes_the_plan_and_an_impossible_pin_says_so():
    s = S.model_copy(update={"budget": 3})
    out = solve(s)
    # $3 buys no full reading of four calls; the two gaps of a cost $2 and save 50 seconds
    assert (out["fields"]["a"]["chosen"], out["fields"]["b"]["chosen"]) == ("rules+small", "hand")
    assert out["bill"] == 2 and not out["over_budget"]
    forced = solve(s, pins={"b": "large"})
    # nothing fits, so a is not starved to shave dollars: large reads all calls anyway and answers a for cents
    assert forced["over_budget"] and forced["bill"] == 40
    answers_cost = s.model_copy(update={"answer_tokens": 1000, "large_out": 1})
    forced = solve(answers_cost, pins={"b": "large"})
    assert forced["fields"]["a"]["chosen"] == "rules+large"


def test_swap_shows_what_one_change_would_do():
    swap = option(solve(), "b", "large")["swap"]
    # a stays on small: bill 4 + 40 = 44 against 4, rep 20 + 20 = 40 s against 70 s
    assert (swap["total"], swap["bill"], swap["hours"] * 3600) == (10, 40, pytest.approx(-30))


def test_upper_bound_matches_the_textbook():
    # no error in n: 1 - 0.05 ** (1 / n)
    assert p.upper(0, 40) == pytest.approx(100 * (1 - 0.05 ** (1 / 40)), abs=1e-6)
    # one error in 40: (1-p)^40 + 40p(1-p)^39 = 0.05 at p = 0.11319
    assert p.upper(1, 40) == pytest.approx(11.319, abs=0.001)
    assert p.upper(4, 4) == 100
    assert (p.calls_needed(0, 10), p.calls_needed(1, 10)) == (29, 46)


def test_only_a_proven_field_writes_itself():
    n = 40
    clean = {"hand": src("M" * n, "M" * n), "rules": src("M" * n, "M" * n),
             "small": src("R" * n, "R" * 39 + "W"), "large": src("R" * n, "R" * n)}
    s = S.model_copy(update={"small_in": 0, "large_in": 1000, "budget": 10})
    out = solve(s, sources=clean)
    assert out["fields"]["a"]["mode"] == "auto"
    assert out["fields"]["b"]["mode"] == "confirm"
    # a looser limit lets b through, but one fix of 300 s costs more than 40 looks of 5 s plus one retype
    loose = solve(s, limits={"a": 10, "b": 15}, sources=clean)
    assert option(loose, "b", "small")["proven"] and loose["fields"]["b"]["mode"] == "confirm"
    cheap_fix = solve(s.model_copy(update={"fix_s": 60}), limits={"a": 10, "b": 15}, sources=clean)
    assert cheap_fix["fields"]["b"]["mode"] == "auto"


def test_a_wrong_rule_is_not_rescued_by_the_model_behind_it():
    assert p.chain([list("WRME"), list("RRRR")])[0] == list("WRRR")


def test_solution_is_the_true_minimum():
    """Compare with a plain loop that shares no arithmetic with the vector version."""
    import itertools
    import random
    rnd = random.Random(4)
    for _ in range(8):
        sources = {k: {f: [rnd.choice("RRRWME") for _ in range(6)] for f in "abc"} for k in ("rules", "small", "large")}
        sources["hand"] = {f: [rnd.choice("ME") for _ in range(6)] for f in "abc"}
        prices = {"answer_tokens": 100_000, "small_out": 2, "large_out": 9}
        s = S.model_copy(update={**prices, "budget": rnd.choice([5, 30, 500])})
        limits = dict.fromkeys("abc", 60)
        best = None
        for combo in itertools.product(p.option_names(sources), repeat=3):
            out = p.solve(sources, s, limits, dict(zip("abc", combo, strict=True)))
            if not out["over_budget"]:
                best = min(best or 1e18, out["total"])
        assert p.solve(sources, s, limits, {})["total"] == pytest.approx(best)


def test_the_widest_search_stays_small_in_memory():
    """Ten options on six fields is a million mixes; held at once they ended a 256 MB container."""
    import random
    import tracemalloc
    rnd = random.Random(7)
    fields, names = "abcdef", ("rules", "small", "large", "run")
    sources = {k: {f: [rnd.choice("RRWME") for _ in range(40)] for f in fields} for k in names}
    sources["hand"] = {f: ["M"] * 40 for f in fields}
    tracemalloc.start()
    p.solve(sources, p.Settings(), dict.fromkeys(fields, 50), {})
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    assert peak < 25_000_000


def test_the_plan_says_what_the_test_cannot_rule_out():
    # 210,000 calls a month, five fields that write themselves, no error in 40 each: 1 - 0.05 ** (1 / 40) = 7.2158 %
    from callrollout import bench, main
    sources = {k: v["states"] for k, v in bench.sources().items()}
    out = p.solve(sources, p.Settings(), main.LIMITS, {})
    count = 5 * 210_000 * (1 - 0.05 ** (1 / 40))
    assert out["unseen_wrong"] == 0 and out["unseen_upper"] == pytest.approx(count)
    # 300 seconds of a $60 hour are $5
    assert out["unseen_upper_cost"] == pytest.approx(count * 5)
    strict = p.solve(sources, p.Settings(), dict.fromkeys(main.LIMITS, 1), {})
    assert strict["unseen_upper"] == strict["unseen_upper_cost"] == 0
