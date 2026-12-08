import pytest

from ivr_sim.data import SCENARIOS
from ivr_sim.diagnose import diagnose, validate_log
from ivr_sim.engine import POLICIES, query, run_call
from ivr_sim.evaluate import run as run_eval
from ivr_sim.extract import keyword_features, parse_model
from ivr_sim.flow import FEATURES, build_flow, lint, normalise_features

FULL = build_flow(FEATURES)


def call(scenario, policy, time="14:05"):
    return run_call(FULL, scenario, policy, time)


def test_generated_flows_lint_clean():
    for n in range(1, len(FEATURES) + 1):
        flow = build_flow(FEATURES[:n])
        assert [x for x in lint(flow) if x["severity"] == "error"] == []


def test_feature_closure():
    assert normalise_features({"payment"}) == ["account_lookup", "balance", "payment", "crm_note"]
    assert normalise_features({"bogus"}) == []


def test_lint_catches_each_seeded_mistake():
    f = build_flow(FEATURES)
    del f["nodes"]["pay_api"]["idempotency"]
    del f["nodes"]["lookup"]["on_error"]
    f["nodes"]["pay_check"]["branches"]["yes"] = "pay_api"
    codes = {x["code"] for x in lint(f)}
    assert {"payment_no_idempotency", "api_no_error_branch", "payment_no_confirm"} <= codes


def test_lint_rejects_bad_shape():
    with pytest.raises(ValueError):
        lint({"start": "a", "nodes": {"a": {"type": "wat"}}})


@pytest.mark.parametrize("scenario", list(SCENARIOS))
def test_hardened_never_wrong(scenario):
    assert call(scenario, "hardened")["verdict"]["label"] in {"correct", "failed safe"}


def test_naive_double_charge_on_timeout():
    r = call("slow_payment", "naive")
    assert len(r["charges"]) == 2 and r["verdict"]["label"] == "wrong"
    h = call("slow_payment", "hardened")
    assert len(h["charges"]) == 1 and h["charges"][0]["idempotency_key"]


def test_naive_silent_wrong_balance_and_hardened_fails_safe():
    n, h = call("field_renamed", "naive"), call("field_renamed", "hardened")
    assert any("no balance due" in x for x in n["heard"]) and n["verdict"]["label"] == "wrong"
    assert h["outcome"] == "agent_transfer" and h["charges"] == []
    assert h["transfer_context"]["account"] == "10042"


def test_token_refresh_and_retry_after_are_logged():
    h = call("token_expired", "hardened")
    ops = [(e["op"], e["status"]) for e in h["events"] if e["kind"] == "api"]
    assert ("crm.lookup", 401) in ops and ops.index(("oauth.token", 200)) < len(ops) - 1
    r = call("rate_limited", "hardened")
    assert [e["status"] for e in r["events"] if e.get("op") == "billing.balance"] == [429, 429, 200]
    assert r["duration_ms"] >= 4000


def test_dirty_id_normalised_only_when_hardened():
    assert call("dirty_account_id", "naive")["outcome"] == "agent_transfer"
    h = call("dirty_account_id", "hardened")
    assert h["outcome"] == "paid" and h["charges"][0]["account"] == "513"


def test_after_hours_callback():
    assert call("healthy", "hardened", "22:10")["outcome"] == "callback_booked"
    assert call("healthy", "hardened", "07:59")["outcome"] == "callback_booked"


def test_unknown_names_raise():
    with pytest.raises(KeyError):
        run_call(FULL, "nope", "naive")
    assert set(POLICIES) == {"naive", "hardened"}


def test_diagnose_on_hand_written_log():
    ev = [{"seq": 1, "kind": "api", "op": "billing.balance", "status": 404, "request": {"account": "00513"}, "note": "", "response": {}}]
    assert diagnose(ev, [])["findings"][0]["code"] == "id_format_mismatch"
    with pytest.raises(ValueError):
        validate_log([], None)


def test_duplicate_charge_comes_from_provider_export():
    ev = [{"seq": 1, "kind": "api", "op": "payments.charge", "status": 0, "request": {}, "note": "", "response": {}}]
    d = diagnose(ev, [{"account": "1"}, {"account": "1"}])
    assert [f["code"] for f in d["findings"]] == ["duplicate_charge"] and d["unhandled"] == 1


def test_sql_is_read_only():
    res = call("slow_payment", "naive")
    assert query(res, "SELECT COUNT(*) FROM charges")["rows"][0][0] == 2
    for bad in ("DROP TABLE charges", "SELECT 1; SELECT 2", "UPDATE charges SET amount=0"):
        with pytest.raises(ValueError):
            query(res, bad)


def test_keyword_features_handle_negation():
    assert keyword_features("We do not want callbacks. Business hours apply.") == ["hours_routing"]
    assert "payment" in keyword_features("Callers pay by card.")


def test_parse_model_rejects_off_vocabulary():
    assert parse_model('Sure: ["payment", "balance"]') == ["account_lookup", "balance", "payment", "crm_note"]
    assert parse_model('["teleport"]') is None
    assert parse_model("no list") is None


def test_eval_gate_passes():
    r = run_eval()
    assert r["gate"]["pass"] and r["wrong"][0]["case"].startswith("requirements")
