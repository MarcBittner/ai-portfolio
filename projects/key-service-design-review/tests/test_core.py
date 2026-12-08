import copy

from key_review.checks import BY_ID, CHECKS, verdict_for
from key_review.data import RFCS, get_rfc, good_design
from key_review.evaluate import MUT, run
from key_review.review import deterministic_summary, review


def test_clean_design_ships():
    r = review({"id": "x", "title": "x", "design": good_design()})
    assert r["verdict"] == "SHIP" and r["score"] == 100 and not r["failed"]


def test_three_rfcs():
    got = {k: review(v) for k, v in RFCS.items()}
    assert got["enclave-signer"]["verdict"] == "SHIP WITH CONDITIONS"
    assert got["tx-signer-v2"]["verdict"] == "HOLD" and got["tx-signer-v2"]["failed"][0] in {
        "KEY-EXPORT", "QUORUM", "POLICY-DEFAULT", "LOGS"}
    assert got["key-backup-rework"]["verdict"] == "HOLD"


def test_every_check_is_triggered_by_its_mutation():
    for cid, mut in MUT.items():
        d = copy.deepcopy(good_design())
        mut(d)
        assert review({"id": "m", "title": "m", "design": d})["failed"] == [cid], cid
    assert set(MUT) == set(BY_ID)


def test_contradiction_found_in_prose():
    r = review(get_rfc("tx-signer-v2"))
    export = next(f for f in r["findings"] if f["id"] == "KEY-EXPORT")
    assert any("never leave" in n["text"] for n in export["contradicts"])


def test_three_highs_hold_but_two_do_not():
    assert verdict_for(["RESTORE", "AUDIT"]) == "SHIP WITH CONDITIONS"
    assert verdict_for(["RESTORE", "AUDIT", "ROLLOUT"]) == "HOLD"
    assert verdict_for(["LOGS"]) == "HOLD"


def test_attestation_not_applicable_without_enclave():
    d = good_design()
    d["keys"]["storage"] = "hsm"
    d["attestation"]["verified_before_release"] = False
    assert "ATTEST" not in review({"id": "x", "title": "x", "design": d})["failed"]


def test_signoffs_and_questions_follow_failures():
    r = review(get_rfc("key-backup-rework"))
    assert {s["who"] for s in r["signoffs"]} >= {"Security architect", "Compliance and legal", "SRE lead"}
    assert [q["check"] for q in r["questions"]] == r["failed"]
    assert "HOLD" in deterministic_summary(r)


def test_eval_gate_passes():
    out = run()
    assert out["gate_passed"] and out["wrong"] == [] and len(CHECKS) == 18
