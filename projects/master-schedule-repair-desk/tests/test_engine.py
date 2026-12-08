from msr import draft, engine


def test_selftest_all_pass():
    assert all(r["ok"] for r in engine.selftest())


def test_base_is_clean_and_seats_everyone():
    s = engine.summary(engine._base(), engine.world([]))
    assert s["violations"] == [] and s["unmet"] == 0 and s["total"] == 576


def test_disruption_creates_violations_and_lost_seats():
    s = engine.summary(engine._base(), engine.world(["lab2_closed"]))
    assert len(s["violations"]) == 3 and s["unmet"] > 0


def test_options_are_legal_and_ranked():
    sched, w = engine._base(), engine.world(["lab2_closed"])
    o = engine.options(sched, w)
    assert o["options"] and [c["label"] for c in o["options"]] == list("ABCDE")[: len(o["options"])]
    first = o["options"][0]
    assert all((first["final_open"], first["final_unmet"]) <= (c["final_open"], c["final_unmet"])
               for c in o["options"] if c["final_open"] is not None)


def test_no_certified_substitute_means_abstain():
    assert engine.options(engine._base(), engine.world(["green_leave"]))["options"] == []


def test_replay_applies_legal_and_refuses_illegal_moves():
    sc = ["brooks_pt"]
    sched, w = engine._base(), engine.world(sc)
    m = engine.options(sched, w)["options"][0]
    sched2, _ = engine.replay(sc, [{k: m[k] for k in ("sec", "period", "room", "teacher")}])
    assert len(engine.violations(sched2, w)) < len(engine.violations(sched, w))
    try:
        engine.replay(sc, [{"sec": "S01", "period": 1, "room": "R101", "teacher": "T1"}])
        raise AssertionError("illegal move accepted")
    except ValueError:
        pass


def test_eval_gate():
    ev = engine.evalset()
    assert ev["gate_ok"]
    by = {r["case"]: r for r in ev["rows"]}
    assert by["Brooks part-time and Lab 2 closed"]["ranked_open"] == 0
    assert by["Ms Green on leave"]["ranked_open"] == by["Ms Green on leave"]["open_before"]
    assert ev["mean_pct_ranked"] >= ev["mean_pct_naive"]


def test_draft_guards_all_as_expected():
    assert all(r["ok"] for r in draft.guard_cases())


def test_parse_pick_forms():
    assert draft.parse_pick("pick=c") == "C"
    assert draft.parse_pick("B") == "B"
    assert draft.parse_pick("move the class") is None
