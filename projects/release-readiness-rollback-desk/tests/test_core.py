import pytest

from readiness import burn, delivery, evaluate, gate, gitops, llm
from readiness.data import GOOD_PLAN, RELEASES, WEAK_PLAN


def test_not_ready_names_every_open_item_and_owner():
    res = gate.assess(RELEASES["not-ready"])
    open_items = {i["id"]: i["owner"] for i in res["items"] if not i["ok"]}
    assert res["verdict"] == "NO-GO"
    assert open_items == {"e2e": "QA owner", "security": "Security / GRC", "rollback": "Release owner"}


@pytest.mark.parametrize("rid", [r for r in RELEASES if r != "not-ready"])
def test_other_samples_are_ready(rid):
    assert gate.assess(RELEASES[rid])["verdict"] == "GO"


def test_plan_rules():
    assert all(gate.review_plan(GOOD_PLAN).values())
    assert not any(gate.review_plan(WEAK_PLAN).values())


@pytest.mark.parametrize("rid,decision,slo", [
    ("clean", "promote", None), ("blip", "promote", None), ("quality-drop", "rollback", "task_success"),
    ("error-spike", "rollback", "availability"), ("customer", "hold-for-customer", "latency")])
def test_rollout_decisions(rid, decision, slo):
    out = burn.rollout(RELEASES[rid])
    assert out["decision"] == decision
    assert (out["trip"] or {}).get("slo") == slo
    if slo:
        assert out["bad_requests_gated"] < out["bad_requests_all_at_once"]


def test_blip_lights_only_the_short_window():
    assert burn.rollout(RELEASES["blip"])["short_only"] == ["availability"]


def test_manifests_use_the_gate_thresholds():
    rule = gitops.prometheus_rule()
    assert f"> {burn.PAGE_BURN} * 0.001" in rule and f"> {burn.ABORT_BURN} * 0.03" in rule
    assert "automated" not in gitops.application(RELEASES["customer"])
    assert "automated" in gitops.application(RELEASES["clean"])
    assert RELEASES["clean"]["prev_digest"] in gitops.revert_diff(RELEASES["clean"])


def test_investment_follows_recovery_time():
    assert delivery.report()["invest"]["cause"] == "stale E2E evidence"


def test_invented_quote_is_discarded():
    quotes = llm.parse_quotes("TARGET: We restore the nightly snapshot of everything.\nDATA: NONE", "Revert the commit.")
    assert quotes["target"] is None and quotes["data"] == "" and quotes["trigger"] is None


def test_model_cannot_pass_what_rules_fail(monkeypatch):
    plan = "The team has done this before."
    monkeypatch.setattr(llm, "_chat", lambda *a: ("DECIDER: The team has done this before.", "fallback", "small model"))
    row = llm.review(plan, gate.review_plan(plan))["rows"][2]
    assert row["rules"] is False and "rules stand" in row["note"]


def test_update_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "_chat", lambda *a: ("We lost 9999 requests during the rollout today.", "fallback", "small model"))
    out = llm.update("Release a1 stopped at minute 5.")
    assert out["text"] == "Release a1 stopped at minute 5." and "rejected" in out["label"]


def test_eval_gate():
    assert evaluate.run()["passed"]
