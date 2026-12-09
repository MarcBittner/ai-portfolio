from cockpit import fleet, llm, sim


def test_true_features_beat_baseline_on_fresh_seeds():
    r = fleet.review(sim.Config(("lin", "sin", "x2x3"), 1.0))
    assert r["replicates"] and r["delta"] > 0.03


def test_a_claim_can_look_good_on_few_seeds_and_fail_replication():
    rejected = [c for c in fleet.run(13)["claims"] if c["verdict"] == "rejected"]
    assert rejected and all(c["evidence"]["delta"] > 0 and c["review"]["ci_low"] <= 0 for c in rejected)


def test_run_is_deterministic_and_reviewer_filters():
    a, b = fleet.run(13), fleet.run(13)
    assert a["counts"] == b["counts"]
    c = a["counts"]
    assert c["attempts"] == 24 and c["verified"] + c["rejected"] == c["claims"] and c["rejected"] > 0 and c["verified"] > 0
    assert all(x["review"]["replicates"] for x in a["verified_board"])


def test_review_uses_seeds_the_claimant_never_saw():
    res = fleet.run(13)
    for c in res["claims"]:
        assert not set(c["evidence"]["seeds"]) & set(c["review"]["seeds"])


def test_grounding_rejects_invented_numbers():
    facts = '{"replicated_gain": 0.31}'
    assert llm.grounded("Gain is 0.31", facts)
    assert not llm.grounded("Gain is 0.99", facts)


def test_template_matches_verdict():
    res = fleet.run(13)
    v = llm.template(llm.facts(res["verified_board"][0]))
    r = llm.template(llm.facts(next(c for c in res["claims"] if c["verdict"] == "rejected")))
    assert "stands" in v and "rejected" in r


def test_note_must_agree_with_verdict():
    assert llm.consistent("The claim does not replicate.", "rejected")
    assert not llm.consistent("The evidence supports the claim.", "rejected")
    assert llm.consistent("The claim replicates and stands.", "verified")
    assert not llm.consistent("The claim is rejected.", "verified")
