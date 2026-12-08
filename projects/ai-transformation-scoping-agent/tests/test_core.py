from scoping import evaluate, prototype
from scoping.data import PROCESSES, get_customer, samples
from scoping.extract import extract, grounded
from scoping.score import rank, risks


def test_extract_normalises_rates_and_cites_sentences():
    f = extract("Staff receive about 2,000 tickets a month. Each takes 90 minutes on average. About 12% come back wrong. "
                "Nothing is written down. The tool has no API. It depends on judgement.")
    assert f["per_week"]["value"] == 462 and f["minutes"]["value"] == 90 and f["error_pct"]["value"] == 12
    assert not f["rules"]["value"] and not f["api"]["value"] and f["judgment"]["value"]
    assert f["error_pct"]["evidence"].startswith("About 12%") and grounded(f)


def test_extraction_matches_hand_written_truth_for_every_process():
    for procs in PROCESSES.values():
        for p in procs:
            f = extract(p["text"])
            for k, want in p["truth"].items():
                got = f[k]["value"]
                assert got == want or (not isinstance(want, bool) and abs(got - want) <= 1), (p["id"], k, got, want)


def test_most_hours_is_not_the_pick_and_pick_has_a_sample():
    for cid in ("ridgeway", "calder", "pinecrest"):
        r = rank(cid)
        assert r["pick_differs"]
        assert r["ranked"][0]["sampled"]
        assert [x["rank"] for x in r["ranked"]] == [1, 2, 3, 4]


def test_risks_cite_a_source_and_flag_the_new_channel():
    for cid in ("ridgeway", "calder", "pinecrest"):
        assert all(r["sources"] and all(s for s in r["sources"]) for r in risks(cid))
    assert any("channel" in r["text"] for r in risks("pinecrest"))
    assert any("privacy review" in r["text"] for r in risks("calder"))


def test_samples_are_deterministic_and_pinecrest_training_lacks_the_new_channel():
    assert samples("ridgeway", "holdout") == samples("ridgeway", "holdout")
    assert "portal_v2" not in {r["source"] for r in samples("pinecrest", "train")}
    assert {r["source"] for r in samples("pinecrest", "fixbatch")} == {"portal_v2"}
    assert "portal_v2" in {r["source"] for r in samples("pinecrest", "holdout")}


def test_clean_customers_pass_the_gate_and_are_not_perfect_by_construction():
    for cid in ("ridgeway", "calder"):
        v = prototype.validate(cid, prototype.train(cid))
        assert v["ready"], v["checks"]
        assert v["metrics"]["precision_lower95"] < v["metrics"]["precision"] or v["metrics"]["precision"] < 1


def test_drift_blocks_pinecrest_and_the_diagnosis_names_the_channel():
    m = prototype.train("pinecrest")
    v = prototype.validate("pinecrest", m)
    assert not v["ready"] and v["sources"]["portal_v2"]["automation"] == 0
    d = prototype.diagnose("pinecrest", m, v)
    assert d["cause"] == "input_drift" and d["source"] == "portal_v2" and d["evidence"]["unseen_words"]
    assert "retrain" in d["fix"]


def test_fix_clears_the_gate_without_touching_the_holdout():
    before = set(r["text"] for r in samples("pinecrest", "holdout"))
    assert not before & set(r["text"] for r in samples("pinecrest", "fixbatch"))
    v = prototype.validate("pinecrest", prototype.train("pinecrest", with_fix=True))
    assert v["ready"] and v["sources"]["portal_v2"]["automation"] > 0.4


def test_human_only_classes_are_never_the_automated_decision():
    c = get_customer("pinecrest")["classes"]
    m = prototype.train("pinecrest", True)
    for r in samples("pinecrest", "holdout"):
        p = m.predict(r["text"])
        if not p["abstain"] and not c[p["label"]]:
            assert p["label"] in ("complaint", "fraud_tip")


def test_impact_conservative_is_not_above_point_estimate():
    v = prototype.validate("ridgeway", prototype.train("ridgeway"))
    i = prototype.impact("ridgeway", v["metrics"])
    assert 0 < i["hours_saved_conservative"] <= i["hours_saved"] < i["hours_before"]


def test_wilson_lower_bound():
    assert prototype.wilson_lower(0, 0) == 0
    assert 0.96 < prototype.wilson_lower(100, 100) < 0.99


def test_eval_gate_passes_offline():
    out = evaluate.run()
    assert out["gate_pass"]
    assert out["gates"]["false_ready"] == 0
    assert out["faults"]["diagnosed_correctly"] == out["faults"]["n"] == 9
