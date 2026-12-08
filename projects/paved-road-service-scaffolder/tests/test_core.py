import pytest

from paveroad import generate, rules
from paveroad.data import SAMPLES
from paveroad.intake import IntakeError, extract


def spec(name):
    return extract(SAMPLES[name]["text"])[0]


def ids(s):
    return {f["rule_id"] for f in rules.evaluate(s)}


def test_extract_messy_request_with_evidence():
    s, ev = extract(SAMPLES["payout-webhook"]["text"])
    assert s["name"] == "payout-status-webhook"
    assert s["ingress"] == "public" and s["data_class"] == "financial"
    assert s["subscribes"] == ["payout-events"] and s["publishes"] == ["ledger-events"]
    assert s["secrets_in_env"] and s["sa_roles"] == ["roles/editor"]
    assert s["envs"] == ["staging", "prod"] and s["cost_center"] == "cc-4410"
    assert "editor role" in ev["sa_roles"]


def test_extract_dlq_attempts_and_slo():
    s = spec("disbursement-worker")
    assert s["dlq"] and s["max_delivery_attempts"] == 5 and s["slo_target"] == 99.9 and s["synthetic_check"]
    assert s["secrets"] == ["card-network-key"] and not s["secrets_in_env"]


def test_empty_and_long_requests_rejected():
    with pytest.raises(IntakeError):
        extract("   ")
    with pytest.raises(IntakeError):
        extract("x " * 3000)


def test_rules_per_sample():
    assert ids(spec("payout-webhook")) == {"PR-001", "PR-002", "PR-003", "PR-004", "PR-005", "PR-006"}
    assert ids(spec("disbursement-worker")) == {"PR-006", "PR-007", "PR-009"}
    assert ids(spec("ledger-export")) == set()
    assert ids(spec("fraud-scorer")) == {"PR-005", "PR-008"}


def test_each_fix_clears_its_own_finding_without_new_ones():
    s0 = spec("payout-webhook")
    for rid in ids(s0):
        fixed = rules.apply_fix(s0, rid)
        assert rid not in ids(fixed)
        assert ids(fixed) <= ids(s0) - {rid}


def test_apply_all_reaches_clean():
    for name in SAMPLES:
        assert not rules.evaluate(rules.apply_all(spec(name)))


def test_slo_fix_never_lowers_a_higher_target():
    s = spec("ledger-export") | {"slo_target": 99.99, "synthetic_check": False}
    assert rules.apply_fix(s, "PR-005")["slo_target"] == 99.99


def test_roles_come_from_usage_never_the_request():
    s = rules.apply_all(spec("payout-webhook"))
    roles = rules.derived_roles(s)
    assert "roles/editor" not in roles
    assert {"roles/cloudsql.client", "roles/pubsub.subscriber", "roles/pubsub.publisher",
            "roles/secretmanager.secretAccessor"} <= set(roles)
    assert "roles/cloudsql.client" not in rules.derived_roles(spec("ledger-export"))


def test_pack_for_fixed_request_has_dlq_audit_and_gated_prod():
    s = rules.apply_all(spec("payout-webhook"))
    files = generate.pack(s)
    tf = files["main.tf"]
    assert "payout-events-dlq" in tf and "max_delivery_attempts = 5" in tf
    assert "retention_days = 2555" in tf
    assert "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER" in tf and "google_compute_security_policy" in tf
    assert "needs: apply-staging" in files[".github/workflows/deploy.yml"]
    assert "burn 1h" in files["monitoring.tf"] and "uptime_check" in files["monitoring.tf"]


def test_cost_is_deterministic_and_sums():
    c = generate.cost(spec("disbursement-worker"))
    assert c["total_usd"] == round(sum(e["total_usd"] for e in c["environments"]), 2)
    assert generate.cost(spec("disbursement-worker")) == c
