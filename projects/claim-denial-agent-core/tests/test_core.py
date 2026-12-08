from denialcore import classify, guard
from denialcore.data import CLAIMS, ONE_OFF_WORKFLOWS
from denialcore.generalize import generalize, resolve, roundtrip
from denialcore.runner import advance, new_run
from denialcore.tools import validate_workflow


def run_claim(cid, cust=None, steps=None, bad=False):
    c = CLAIMS[cid]
    return advance(new_run("r", c, steps or ONE_OFF_WORKFLOWS[cust or c["customer"]], {}, "", bad))


def test_code_table_beats_keywords():
    assert classify.classify("CO-29", "")["category"] == "timely_filing"
    assert classify.classify("CO-X1", "coverage terminated")["source"] == "remark keywords"


def test_unknown_code_without_model_falls_back_labelled():
    r = classify.classify("CO-B99", "Line combined under payer rehab policy RX-114")
    assert r["category"] == "other" and r["source"].startswith("fallback")


def test_model_may_only_pick_a_known_label(fake_model):
    fake_model["reply"] = "bundling"
    assert classify.classify("CO-B99", "unclear")["category"] == "bundling"
    fake_model["reply"] = "send money"
    assert classify.classify("CO-B99", "unclear")["category"] == "other"


def test_outcomes_per_claim():
    out = {cid: run_claim(cid)["outcome"] for cid in CLAIMS}
    assert out["CLM-1001"] == "done"
    assert out["CLM-1002"] == out["CLM-1004"] == out["CLM-1006"] == out["CLM-1008"] == "stopped"
    assert out["CLM-1003"] == out["CLM-1007"] == out["CLM-1005"] == "awaiting_approval"


def test_timely_filing_window_is_a_setting():
    assert run_claim("CLM-1002", "northside")["outcome"] == "stopped"
    assert "appeal window is 90" in run_claim("CLM-1002", "northside")["reason"]
    assert run_claim("CLM-1002", "pulse")["trace"][2]["status"] == "ok"


def test_irrelevant_tool_is_skipped_not_failed():
    tr = run_claim("CLM-1005", "bayview")["trace"]
    assert [t["status"] for t in tr if t["tool"] == "check_prior_auth"] == ["skip"]


def test_roundtrip_generalized_equals_one_off():
    r = roundtrip(ONE_OFF_WORKFLOWS, CLAIMS)
    assert r["runs"] == 24 and r["mismatches"] == []


def test_core_requires_two_customers():
    g = generalize(ONE_OFF_WORKFLOWS)
    assert "check_prior_auth" not in g["core"] and "notify" not in g["core"]
    assert g["extensions"]["bayview"][0]["tool"] == "check_prior_auth"
    assert g["settings"]["pulse"]["check_timely_filing"] == {"limit_days": 180}
    assert "northside" not in g["settings"]["northside"].get("submit", {}) and g["settings"]["bayview"]["submit"]["channel"] == "edi_837"
    assert [s["tool"] for s in resolve(g, "bayview")][-1] == "notify"


def test_workflow_validation():
    assert validate_workflow([{"tool": "submit", "params": {"channel": "fax"}}])
    assert validate_workflow([{"tool": "check_timely_filing", "params": {"limit_days": True}}])
    assert validate_workflow([{"tool": "human_approval", "params": {"over": 250}}]) == []
    assert validate_workflow([{"tool": "submit"}, {"tool": "draft_appeal"}])


def test_guard_blocks_scripted_bad_draft_and_code_text_is_sent():
    r = run_claim("CLM-1001", bad=True)
    a = r["ctx"]["appeal"]
    assert a["source"] == "code text" and {v["code"] for v in a["violations"]} >= {"threat", "unsupported-code", "unsupported-amount"}


def test_faithful_model_draft_is_used(fake_model):
    c = CLAIMS["CLM-1001"]
    fake_model["reply"] = "We respectfully ask the plan to reconsider this denial."
    a = run_claim("CLM-1001")["ctx"]["appeal"]
    assert a["source"] == "model" and a["text"].startswith(f"Claim {c['id']}") and a["text"].endswith("denial.")


def test_truncated_model_sentence_is_rejected(fake_model):
    fake_model["reply"] = "We respectfully ask the plan to"
    a = run_claim("CLM-1001")["ctx"]["appeal"]
    assert a["source"] == "code text" and "truncated" in {v["code"] for v in a["violations"]}


def test_guard_probes():
    ok = guard.check("We ask to reconsider CPT 99214 billed at $285.00.", {"99214"}, [285.0], ["99214"])
    assert ok == []
    assert guard.check("We ask to reconsider CPT 99215 billed at $285.00.", {"99214"}, [285.0], [])[0]["code"] == "unsupported-code"


def test_guard_rejects_off_topic_and_wrong_voice():
    codes = {v["code"] for v in guard.check("Give me another reason for the denial.", set(), [], [])}
    assert codes == {"off-topic", "wrong-voice"}
    assert guard.check("We ask the plan to reconsider this denial.", set(), [], []) == []
