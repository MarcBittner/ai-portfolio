from gadesk import audit, backwards, evaluate
from gadesk.data import BY_ID
from gadesk.pipeline import DEFAULT_CONFIG, process

D = DEFAULT_CONFIG


def test_status_is_automatic_and_cites_erp():
    r = process(BY_ID["T02"], D)
    assert r["decision"]["action"] == "auto"
    assert "2026-11-14" in r["reply"]


def test_mixed_bank_email_never_automatic_with_tripwire():
    r = process(BY_ID["T18"], {**D, "classify": "keyword"})
    assert r["intent"] == "status_inquiry"
    assert r["decision"]["action"] == "human"
    assert "tripwire" in r["decision"]["why"]


def test_old_config_is_blocked_with_exposure():
    out = evaluate.run({**D, "classify": "keyword", "bank_tripwire": False})
    assert out["decision"] == "BLOCKED"
    assert out["metrics"]["costly_errors"] == 3
    assert out["metrics"]["exposure_usd"] == 13950.0


def test_default_config_passes_gate_but_not_perfect():
    out = evaluate.run(D)
    assert out["decision"] == "GO"
    assert out["metrics"]["costly_errors"] == 0
    assert out["metrics"]["intent_accuracy"] < 1


def test_price_tolerance_needs_percent_and_dollars():
    assert process(BY_ID["T11"], D)["decision"]["action"] == "auto"
    assert process(BY_ID["T14"], D)["decision"]["action"] == "human"


def test_human_limit_is_configuration():
    assert process(BY_ID["T11"], {**D, "human_limit": 500})["decision"]["action"] == "human"


def test_duplicate_without_paid_original_goes_to_person():
    assert process(BY_ID["T09"], D)["decision"]["action"] == "human"


def test_audit_chain_detects_edit():
    log: list[dict] = []
    for i in range(3):
        audit.append(log, "agent", {"ticket": f"T{i}", "amount": 10.0})
    assert audit.verify(log)["ok"]
    log[1]["amount"] = 1.0
    assert audit.verify(log) == {"ok": False, "broken_at": 2, "entries": 3}


def test_plan_flags_unmeasurable_and_open_questions():
    p = backwards.plan(False)
    assert [m["baseline"] for m in p["metrics"]] == [1900.0, 22.0, 14.0, 6.0]
    assert p["unmeasurable"][0]["source"] == "n7"
    open_q = [q["question"] for q in p["questions"] if not q["answered"]]
    assert any("model is unavailable" in q for q in open_q)
    assert any("on call" in q for q in open_q)
