from desk import engine


def test_risky_plan_blocks_on_instance_replace_and_versioning():
    r = engine.review_plan("risky-replace")
    rules = {f["rule"] for f in r["findings"]}
    assert r["verdict"] == "block"
    assert {"replace-stateful", "recordings-versioning-off", "open-ingress"} <= rules


def test_safe_plan_applies_and_lists_checks():
    r = engine.review_plan("safe-queue-change")
    assert r["verdict"] == "apply" and r["findings"] == []
    assert any("list-queues" in c["command"] for c in r["cli_checks"])


def test_flow_replace_with_kms_rotation_off_blocks():
    assert engine.review_plan("flow-replace")["verdict"] == "block"


def test_rca_picks_concurrency_change_over_earlier_events():
    r = engine.rca("flow-change-drop")
    assert r["cause"]["event"] == "UpdateFunctionConfiguration" and r["cause"]["time"] == "10:06"
    assert r["mttr_minutes"] == 9 and r["drop_percent"] > 90


def test_rca_unrelated_change_is_not_an_incident():
    r = engine.rca("unrelated-change")
    assert not r["material"] and r["cause"] is None


def test_dr_scores_from_timestamps():
    assert engine.dr("pass")["verdict"] == "pass"
    slow = engine.dr("slow")
    assert slow["rto_minutes"] == 90 and slow["rpo_minutes"] == 90 and slow["verdict"] == "fail"
    assert engine.dr("unvalidated")["verdict"] == "fail"
