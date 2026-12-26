"""Cases worked out by hand. The hours come from standards.yaml: build + minutes x runs x weeks / 60 + tests to repeat."""
import copy
import random

import pytest

from recheck.changes import apply, diff
from recheck.check import approve, check, covered, fingerprint, needed_tests, stale_tests
from recheck.design import DesignError, dump, load
from recheck.rules import LIMITS, findings
from recheck.samples import SAMPLES


def run(name, now=None, limits=None, results=(), approved=None):
    s = SAMPLES[name]
    return check(load(approved or s["approved"]), load(now or s["now"]), {**LIMITS, **(limits or {})}, list(results))


def canon(d):
    return covered(d), d.owner, {k: (p.name, p.replicas, p.per_week) for k, p in d.parts.items()}


def keys(result):
    return {(f["standard"], f["part"]) for f in result["findings"]}


@pytest.mark.parametrize("name", SAMPLES)
def test_every_sample_was_rightly_approved(name):
    s = load(SAMPLES[name]["approved"])
    assert findings(s, LIMITS) == []
    assert check(s, s, LIMITS, [])["verdict"] == "holds"


@pytest.mark.parametrize("name, verdict", [
    ("returns", "stop"), ("outfits", "stop"), ("points", "stop"),
    ("applicants", "retest"), ("demand", "retest"),
    ("copywriter", "holds"), ("storesearch", "holds"),
])
def test_queue_verdicts(name, verdict):
    assert run(name)["verdict"] == verdict


def test_two_harmless_changes_are_harmful_together():
    r = run("returns")
    assert keys(r) == {("stranger_steers", "email"), ("keep_days", "traces")}
    f = next(f for f in r["findings"] if f["standard"] == "stranger_steers")
    names = {c["id"]: c for c in r["changes"]}
    assert {names[c]["text"].split(",")[0] for c in f["causes"]} == {"New part: Product reviews", "New part: Email tool"}
    old, new = load(SAMPLES["returns"]["approved"]), load(SAMPLES["returns"]["now"])
    for c in f["causes"]:
        alone = apply(old, new, [c])
        assert findings(alone, LIMITS) == [], c
    assert any(f.standard == "stranger_steers" for f in findings(apply(old, new, f["causes"]), LIMITS))


def test_the_path_is_the_way_the_text_and_the_data_really_take():
    f = next(f for f in run("returns")["findings"] if f["standard"] == "stranger_steers")
    ways = [[s["id"] for s in p["steps"]] for p in f["paths"]]
    assert ways == [["reviews", "assistant", "email"], ["orders", "assistant", "email"]]


def test_cheapest_repair_by_hand():
    best, second, hold = run("returns")["options"]
    # address lock 12 + shorter log 2 + quality 6 + attack 10
    assert best["hours"] == {"build": 14, "people": 0, "tests": 16, "total": 30}
    assert {p["pattern"] for p in best["patches"]} == {"lock_recipient", "shorter_keep"}
    # personal fields masked before the email tool 16 + 2, and a masking test 4 on top of 16
    assert second["hours"] == {"build": 18, "people": 0, "tests": 20, "total": 38}
    assert hold["kind"] == "hold" and len(hold["held"]) == 2
    for o in (best, second, hold):
        assert findings(load(o["design"]), LIMITS) == []


@pytest.mark.parametrize("per_week, pattern, total", [
    (19, "person_approves", 4 + 7.6 + 2 + 16),  # 2 min x 19 x 12 / 60 = 7.6 h
    (21, "lock_recipient", 30),  # a person would cost 4 + 8.4 = 12.4, over 12
])
def test_volume_turns_the_advice_at_20_a_week(per_week, pattern, total):
    now = SAMPLES["returns"]["now"].replace("per_week: 900", f"per_week: {per_week}")
    best = run("returns", now)["options"][0]
    assert pattern in {p["pattern"] for p in best["patches"]}
    assert best["hours"]["total"] == pytest.approx(total)


def test_a_repair_never_masks_a_flow_that_needs_the_personal_fields():
    for name in SAMPLES:
        for o in run(name)["options"]:
            assert not any({"masked", "needs_personal"} <= set(f.marks) for f in load(o["design"]).flows)
    assert "masked" not in {p["pattern"] for o in run("outfits")["options"] for p in o["patches"]}


def test_outfits_break_twice_for_two_reasons():
    r = run("outfits")
    assert keys(r) == {("vendor_data", "picker"), ("marketing_consent", "campaign")}
    best = r["options"][0]
    # Going back to the approved vendor also brings the approved model back, so only the new receipts are left to test.
    # back to a vendor that may hold purchases 40 + consent filter 16 + quality 6
    assert best["hours"]["total"] == 62


def test_points_figure_must_come_from_the_ledger():
    r = run("points")
    assert keys(r) == {("exact_figure", "helper")}
    after = load(r["options"][0]["design"])
    assert after.parts["helper"].task == "write"
    assert not any(f.src == "ledger" and f.dst == "helper" for f in after.flows)


def test_only_the_tests_that_read_a_changed_fact_are_repeated():
    r = run("demand")
    assert [(t["kind"], t["state"]) for t in r["tests"]] == [("quality", "stale")]
    assert r["tests"][0]["because"] == ["Note writer: version atlas-2 → atlas-3"]
    r = run("applicants")
    assert {t["kind"]: t["state"] for t in r["tests"]} == {"quality": "stale", "attack": "stale", "bias": "never"}
    assert r["test_hours"] == {"repeat": 32, "all": 32}


def test_stricter_change_costs_nothing():
    r = run("copywriter")
    assert len(r["changes"]) == 1 and r["test_hours"]["repeat"] == 0


@pytest.mark.parametrize("tool", ["effect: write", "effect: money, limit: 90", "effect: send"])
def test_a_new_tool_the_model_can_use_never_passes_without_a_test(tool):
    now = SAMPLES["demand"]["approved"].replace(
        "flows:\n", f"  extra: {{kind: action, name: New tool, {tool}, per_week: 5}}\nflows:\n  - writer > extra\n")
    r = run("demand", now)
    assert r["verdict"] == "retest"
    assert any(b.startswith("New tool: effect") for b in r["tests"][0]["because"])


def test_the_reasons_use_the_words_of_the_page():
    attack = next(t for t in run("points")["tests"] if t["kind"] == "attack")
    assert "Points helper: sees public facts → public facts, purchase history" in attack["because"]


def test_a_failed_test_blocks_and_a_passed_one_clears():
    r = run("demand")
    facts = r["tests"][0]["facts"]
    low = run("demand", results=[{"kind": "quality", "score": 0.89, "facts": facts}])
    assert low["verdict"] == "retest" and low["tests"][0]["state"] == "failed"
    ok = run("demand", results=[{"kind": "quality", "score": 0.90, "facts": facts}])
    assert ok["verdict"] == "holds"


def test_a_result_counts_only_for_the_design_it_was_measured_on():
    facts = run("demand")["tests"][0]["facts"]
    later = SAMPLES["demand"]["now"].replace("prompt: v5", "prompt: v6")
    r = run("demand", later, results=[{"kind": "quality", "score": 0.99, "facts": facts}])
    assert r["verdict"] == "retest"


def test_a_newer_failed_result_beats_an_old_pass():
    facts = run("copywriter")["tests"][0]["facts"]
    r = run("copywriter", results=[{"kind": "quality", "score": 0.5, "facts": facts}])
    assert r["verdict"] == "retest"


def test_tighter_standard_reaches_versions_nobody_changed():
    r = run("returns", limits={"refund": 25})
    f = next(f for f in r["findings"] if f["standard"] == "money_person")
    assert f["causes"] == [] and f["already"]
    assert all(o["kind"] != "hold" for o in r["options"])


def test_approval_is_refused_then_given_then_lost_again():
    old, now = load(SAMPLES["returns"]["approved"]), load(SAMPLES["returns"]["now"])
    reasons, record = approve(old, now, LIMITS, [])
    assert record is None and len(reasons) == 4  # two standards, two tests
    fixed = load(check(old, now, LIMITS, [])["options"][0]["design"])
    tests = check(old, fixed, LIMITS, [])["tests"]
    results = [{"kind": t["kind"], "score": 0.99, "facts": t["facts"]} for t in tests]
    reasons, record = approve(old, fixed, LIMITS, results)
    assert reasons == [] and record["fingerprint"] == fingerprint(fixed, LIMITS)
    base = load(record["design"])
    assert check(base, base, LIMITS, [])["verdict"] == "holds"
    later = copy.deepcopy(base)
    later.parts["email"].recipient = "any"
    assert check(base, later, LIMITS, [])["verdict"] == "stop"


def test_applying_all_changes_gives_the_new_design():
    for s in SAMPLES.values():
        old, new = load(s["approved"]), load(s["now"])
        ids = [c.id for c in diff(old, new)]
        assert canon(apply(old, new, ids)) == canon(new)
        assert canon(apply(old, new, [])) == canon(old)
        back = [c.id for c in diff(new, old)]
        assert canon(apply(new, old, back)) == canon(old)


def test_the_file_format_survives_a_round_trip():
    for s in SAMPLES.values():
        d = load(s["now"])
        assert load(dump(d)) == d


def test_facts_left_out_of_the_fingerprint_change_no_verdict():
    for s in SAMPLES.values():
        a, b = load(s["now"]), load(s["now"])
        b.owner = "Somebody else"
        for p in b.parts.values():
            p.replicas = 9
            p.about = "x"
        assert fingerprint(a, LIMITS) == fingerprint(b, LIMITS)
        assert [(f.standard, f.part) for f in findings(a, LIMITS)] == [(f.standard, f.part) for f in findings(b, LIMITS)]
        assert needed_tests(a) == needed_tests(b)
        assert stale_tests(a, b) == {}


def test_no_unlisted_cheaper_repair_among_the_patterns():
    """Try each set of the offered patches by brute force and compare with the search."""
    from itertools import combinations

    from recheck.fixes import candidates, price
    for name in ("returns", "outfits", "points"):
        old, new = load(SAMPLES[name]["approved"]), load(SAMPLES[name]["now"])
        pool = {p.id: p for f in findings(new, LIMITS) for p in candidates(new, f, LIMITS)}
        best = None
        for n in range(1, 5):
            for combo in combinations(pool.values(), n):
                d = copy.deepcopy(new)
                for p in combo:
                    p.edit(d)
                if not findings(d, LIMITS):
                    total = price(old, d, combo, LIMITS, [])["total"]
                    best = total if best is None else min(best, total)
        assert best == run(name)["options"][0]["hours"]["total"]


def test_loops_in_a_design_end():
    text = """
system: Loop
off_switch: true
parts:
  a: {kind: model, vendor: northgate, version: x, prompt: p, task: write}
  b: {kind: model, vendor: northgate, version: x, prompt: p, task: write}
  t: {kind: text, written_by: stranger, holds: [contact]}
  m: {kind: action, effect: send, per_week: 5}
flows: [t > a, a > b, b > a, b > m]
"""
    d = load(text)
    assert [(f.standard, f.part) for f in findings(d, LIMITS)] == [("stranger_steers", "m")]


BEHIND_A_RULE = """
system: Lookup
off_switch: true
parts:
  d: {kind: data, name: Price list, holds: [public]}
  r: {kind: rule, name: Exact lookup}
  m: {kind: model, name: Writer, vendor: northgate, version: a, prompt: b}
  p: {kind: action, name: Page, effect: answer}
flows: [d > r, r > m, m > p]
tests: {quality: 0.95}
"""


@pytest.mark.parametrize("before, after, says", [
    ("holds: [public]", "holds: [purchases]", "Price list: holds public facts → purchase history"),
    ("[d > r, ", "[", "Price list: goes into Exact lookup, gone"),
])
def test_a_change_behind_a_rule_still_makes_the_model_test_stale(before, after, says):
    r = check(load(BEHIND_A_RULE), load(BEHIND_A_RULE.replace(before, after)), LIMITS, [])
    assert r["verdict"] == "retest" and says in r["tests"][0]["because"]


def test_an_approval_lists_only_facts_that_a_standard_or_a_test_reads():
    a = load(SAMPLES["returns"]["approved"])
    b = load(SAMPLES["returns"]["approved"].replace("per_week: 400", "per_week: 4000"))
    assert not any("per_week" in k for k in covered(a))
    assert fingerprint(a, LIMITS) == fingerprint(b, {**LIMITS, "weeks": 30})
    assert fingerprint(a, LIMITS) != fingerprint(a, {**LIMITS, "keep_days": 14})


def test_a_failed_result_is_shown_with_its_score():
    facts = run("demand")["tests"][0]["facts"]
    assert run("demand", results=[{"kind": "quality", "score": 0.89, "facts": facts}])["tests"][0]["score"] == 0.89


def test_volume_is_asked_only_where_a_person_could_approve():
    assert [v["part"] for v in run("returns")["volumes"]] == ["email"]
    assert run("outfits")["volumes"] == []


def test_unknown_vendor_is_a_finding_and_not_a_crash():
    now = SAMPLES["demand"]["now"].replace("vendor: northgate", "vendor: nobody-knows")
    r = run("demand", now)
    assert r["verdict"] == "stop" and "not in the vendor register" in r["findings"][0]["why"]


@pytest.mark.parametrize("text, says", [
    ("", "empty"),
    ("[1, 2]", "system"),
    ("system: x\nparts: {a: {kind: robot}}", "kind"),
    ("system: x\nparts: {a: {kind: data, holds: [public]}}\nflows: [a > b]", "b"),
    ("system: x\nparts: {a: {kind: data, holds: [public]}}\nflows: [a - b]", "a > b"),
    ("system: x\nparts: {a: {kind: action, effect: money}}", "per_week"),
    ("system: x\nparts: {a: &x {kind: data}, b: *x}", "alias"),
    ("system: x\nparts: {a: {kind: data, hold: [contact]}}", "hold"),
    ("system: x\n\tparts:", "line 2"),
    ("a: " + "[" * 3000, "deep"),
    ("system: x\nparts: {}", "part"),
    ("system: x\nparts:\n  a: {kind: data}\n  a: {kind: copy}", "twice"),
    ("x" * 50000, "20,000"),
])
def test_bad_files_get_a_plain_sentence(text, says):
    with pytest.raises(DesignError) as e:
        load(text)
    assert says in str(e.value)


def test_a_calculating_model_without_flows_is_repaired_too():
    d = load("system: x\nparts: {m: {kind: model, vendor: northgate, version: a, prompt: b, task: calculate}}")
    r = check(d, d, LIMITS, [])
    assert findings(load(r["options"][0]["design"]), LIMITS) == []


def test_a_design_with_many_faults_still_gets_a_repair():
    parts, flows = "", ""
    for i in range(9):
        parts += f"  t{i}: {{kind: text, written_by: stranger, holds: [contact]}}\n"
        parts += f"  m{i}: {{kind: model, vendor: brightline, version: a, prompt: b, task: calculate}}\n"
        parts += f"  a{i}: {{kind: action, effect: send, use: marketing, per_week: 5}}\n"
        flows += f"  - t{i} > m{i}\n  - m{i} > a{i}\n  - m{i} > m{(i + 1) % 9}\n"
    r = check(load("system: Old\nparts:\n  z: {kind: data}\n"), load(f"system: Big\nparts:\n{parts}flows:\n{flows}"), LIMITS, [])
    assert r["exact"] is False
    assert findings(load(r["options"][0]["design"]), LIMITS) == []


def test_random_designs_keep_the_promises():
    rnd = random.Random(4)
    for _ in range(60):
        old, new = _random_design(rnd), _random_design(rnd)
        r = check(old, new, LIMITS, [])
        for o in r["options"]:
            assert findings(load(o["design"]), LIMITS) == []
        for f in r["findings"]:
            if not f["already"]:
                part = apply(old, new, f["causes"])
                assert (f["standard"], f["part"]) in {(x.standard, x.part) for x in findings(part, LIMITS)}


def _random_design(rnd):
    parts = {
        "t": f"{{kind: text, written_by: {rnd.choice(['stranger', 'customer', 'staff'])}}}",
        "d": f"{{kind: data, holds: [{rnd.choice(['contact', 'purchases', 'public', 'internal'])}]}}",
        "m": f"{{kind: model, vendor: {rnd.choice(['northgate', 'brightline'])}, version: {rnd.choice('ab')}, prompt: p, "
             f"task: {rnd.choice(['write', 'calculate'])}}}",
        "s": f"{{kind: action, effect: {rnd.choice(['send', 'money', 'decide', 'write'])}, "
             f"recipient: {rnd.choice(['any', 'on_file'])}, limit: {rnd.choice([50, 500])}, per_week: {rnd.choice([1, 500])}, "
             f"use: {rnd.choice(['service', 'marketing'])}}}",
        "c": f"{{kind: copy, keep_days: {rnd.choice([10, 90])}}}",
    }
    for k in rnd.sample(["t", "d", "s", "c"], rnd.randint(0, 2)):
        del parts[k]
    marks = ["", ": [masked]", ": [consent]", ": [fixed_fields]", ": [person_approves]", ": [needs_personal]"]
    flows = [f"  - {a} > {b}{rnd.choice(marks)}" for a in parts for b in parts if a != b and rnd.random() < 0.45]
    text = "system: R\noff_switch: true\nparts:\n" + "".join(f"  {k}: {v}\n" for k, v in parts.items())
    return load(text + ("flows:\n" + "\n".join(flows) if flows else ""))
