import pytest

from swarm import agents, data, evaluate, llm, orchestrator, policy


@pytest.fixture(scope="module")
def ledger():
    recs = data.generate(7)
    return recs, policy.find_violations(recs)


def rec(i, emp="e1", day=1, merchant="M", cat="office", amount=10.0, memo=""):
    return policy.Rec(f"R{i}", emp, day, merchant, cat, amount, memo)


def test_policy_rules():
    recs = [rec(1, merchant="Lucky Star Casino"), rec(2, cat="meals", amount=90), rec(3, cat="meals", amount=91, memo="approved"),
            rec(4, amount=50, day=1), rec(5, amount=50, day=2), rec(6, amount=50, day=9),
            rec(7, merchant="X", amount=300, day=20), rec(8, merchant="X", amount=250, day=20)]
    v = policy.find_violations(recs)
    assert {k: x.cls for k, x in v.items()} == {"R1": "restricted_merchant", "R2": "per_diem", "R5": "duplicate",
                                                 "R7": "split_purchase", "R8": "split_purchase"}
    assert v["R5"].evidence == ("R4", "R5")


def test_split_needs_total_over_limit():
    recs = [rec(1, amount=200, merchant="X"), rec(2, amount=250, merchant="X")]
    assert policy.find_violations(recs) == {}


def test_generation_is_deterministic_and_balanced(ledger):
    recs, truth = ledger
    assert data.generate(7) == recs
    assert len(recs) > 6000
    assert {v.cls for v in truth.values()} == set(policy.CLASSES)


def test_agent_is_reproducible_and_blind_to_split_evidence(ledger):
    recs, truth = ledger
    a = agents.run_agent(7, "x", "large", recs[:50], truth)
    assert a.flagged == agents.run_agent(7, "x", "large", recs[:50], truth).flagged
    dup = next(v for v in truth.values() if v.cls == "duplicate")
    first = next(r for r in recs if r.id == dup.evidence[0])
    second = next(r for r in recs if r.id == dup.evidence[1])
    for seed in range(40):
        assert dup.rec_id not in dict(agents.run_agent(seed, "x", "large", [second], truth).flagged)
    assert first.id != second.id


def test_entity_shards_cover_everything_without_overlap(ledger):
    recs, _ = ledger
    for by in ("chunk", "entity"):
        ids = [r.id for s in orchestrator.shards(recs, by, 70) for r in s]
        assert sorted(ids) == [r.id for r in recs]


def test_entity_sharding_keeps_an_employee_together(ledger):
    recs, _ = ledger
    parts = orchestrator.shards(recs, "entity", 70)
    where = {}
    for i, s in enumerate(parts):
        for r in s:
            where.setdefault(r.emp, set()).add(i)
    assert sum(1 for v in where.values() if len(v) > 1) < 0.3 * len(where)


def test_makespan_respects_workers():
    assert orchestrator.makespan([4, 4, 4, 4], 2) == 8
    assert orchestrator.makespan([4, 4], 8) == 4


def test_score():
    truth = {"a": policy.Violation("a", "per_diem", ("a",)), "b": policy.Violation("b", "per_diem", ("b",))}
    s = orchestrator.score({"a", "z"}, truth)
    assert (s["tp"], s["fp"], s["fn"], s["precision"], s["recall"]) == (1, 1, 1, 0.5, 0.5)


def test_run_is_deterministic(ledger):
    recs, truth = ledger
    s = orchestrator.STRATEGIES["sharded_vote"]
    assert orchestrator.run(s, recs, truth, 7) == orchestrator.run(s, recs, truth, 7)


def test_routed_stops_early_and_beats_baselines():
    res = evaluate.compare((7, 11))
    assert res["gate"]["passed"], res["gate"]
    by = {r["key"]: r for r in res["rows"]}
    assert by["sharded_vote"]["precision"] > by["naive"]["precision"]
    assert by["routed"]["waves_run"] < orchestrator.STRATEGIES["routed"].waves


def test_grounded_rejects_invented_numbers():
    assert llm.grounded("F1 0.9 at 3 dollars", '{"f1": 0.9, "c": 3}')
    assert not llm.grounded("F1 0.95", '{"f1": 0.9}')
    assert not llm.grounded("", "{}")


def test_parse_verdict():
    assert llm.parse_verdict("VIOLATION: duplicate") is True
    assert llm.parse_verdict("ok, within limit") is False
    assert llm.parse_verdict("maybe") is None


def test_pick_disputed_mixes_true_and_false(ledger):
    _, truth = ledger
    t = next(iter(truth))
    t2 = list(truth)[1]
    ids = llm.pick_disputed({t: 1, t2: 1, "RFALSE": 1, "RX": 2}, truth)
    assert set(ids) == {t, t2, "RFALSE"}
