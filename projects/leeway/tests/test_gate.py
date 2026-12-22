import random

import pytest
from conftest import CFG, synthetic

from leeway import criteria, engine, gate, learn


def test_wilson_against_hand_computed_values():
    assert gate.wilson(73, 73) == pytest.approx(73 / (73 + 1.959964**2), abs=1e-6)
    assert gate.wilson(73, 73) >= 0.95 > gate.wilson(50, 50)
    assert gate.wilson(35, 35) >= 0.90 > gate.wilson(34, 34)
    assert gate.wilson(0, 0) == 0.0
    assert gate.cases_needed(1.0, 0.9) == 35
    assert gate.cases_needed(0.85, 0.9) is None


def test_clean_kind_runs_alone_and_coin_toss_does_not(mapping):
    by = {t["type"]: t for t in mapping["types"]}
    assert by["clean"]["verdict"] == "run_alone" and not by["clean"]["errors"]
    assert by["toss"]["verdict"] in ("do_not", "suggest")


def test_shuffled_train_labels_give_no_green_rule():
    train, test = synthetic()
    labels = [c["approve"] for c in train]
    random.Random(9).shuffle(labels)
    for c, v in zip(train, labels, strict=True):
        c["approve"] = v
    m = engine.build_map(train, test, engine.find_rules(train, CFG, {}, {}), CFG, {})
    assert [t for t in m["types"] if t["verdict"] == "run_alone" and not t["approve_every_case"]] == []


def test_no_output_is_ever_deny(mapping):
    rng = random.Random(0)
    for _ in range(500):
        ctype = rng.choice(["clean", "toss", "nope"])
        answers = {f"mentions:{w}": rng.choice(["yes", "no", "unknown", "deny"]) for w in ("receipt", "attached", "nothing")}
        assert gate.check_case(mapping, ctype, answers, {"x": "y"})["action"] in ("approve", "route_to_person")


def test_drift_blocks():
    assert gate.drifted(50, 100, 90, 100)
    assert not gate.drifted(50, 100, 55, 100)
    assert not gate.drifted(0, 0, 1, 1)


def test_approve_every_case_counts_cases_without_facts():
    good = [{"id": f"g{i}", "approve": True, "has_facts": True, "facts": "x", "attrs": {}} for i in range(100)]
    bad = [{"id": f"b{i}", "approve": False, "has_facts": False, "facts": "", "attrs": {}} for i in range(40)]
    r = gate.judge({"paths": []}, good + bad, lambda c: set(), 0.9, 0.95, None)
    assert r["verdict"] not in gate.AUTO and r["approve_every"]["n"] == 140
    loose = gate.judge(gate.APPROVE_ALL, good + bad, lambda c: set(), 0.9, 0.95, None)
    assert loose["verdict"] == "do_not" and loose["covered"] == 140 and len(loose["errors"]) == 40


def test_a_leaf_under_the_target_approves_nothing():
    rows = [{"id": str(i), "approve": i % 5 != 0, "has_facts": True, "facts": "same words here", "attrs": {}} for i in range(200)]
    assert learn.fit(rows, [], None, 0.9)["paths"] == []


def test_invented_quote_is_rejected():
    cases = [{"id": "a", "rationale": "The patient has tried metformin for six months."}]
    found = [{"key": "real", "question": "q?", "quote": "tried metformin for six months", "case": 1},
             {"key": "made_up", "question": "q?", "quote": "tried insulin for six months", "case": 1},
             {"key": "wrong_case", "question": "q?", "quote": "tried metformin", "case": 7}]
    kept, dropped = criteria.verify(found, cases)
    assert [c["key"] for c in kept] == ["real"] and len(dropped) == 2


def test_a_custom_rule_is_scored_on_itself_even_when_approving_everything_passes():
    cases = [{"id": f"g{i}", "approve": True, "has_facts": True, "facts": "x", "attrs": {}} for i in range(100)]
    rule = {"paths": [{"when": [{"condition": "a=yes", "holds": True}]}]}
    r = gate.judge(rule, cases, lambda c: set(), 0.9, 0.95, None, offer_every=False)
    assert r["covered"] == 0 and r["verdict"] == "do_not"
