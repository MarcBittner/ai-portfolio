import pytest

from preflight import engine
from preflight.model import PreflightError, parse
from preflight.scenarios import SCENARIOS


def review(sid):
    return engine.review(SCENARIOS[sid].text)


def codes(sid):
    return sorted(f["code"] for f in review(sid)["findings"])


def test_bank_raises_one_finding_per_check_except_skew():
    assert codes("regulated-bank") == sorted(["REGION", "SCP_ACTION", "EGRESS", "TLS_INSPECTION", "PRIVATE_ENDPOINTS", "K8S_VERSION", "BOUNDARY", "STANDING_ACCESS"])


def test_scp_finding_names_the_statement_and_counts_blocked_actions():
    f = next(x for x in review("regulated-bank")["findings"] if x["code"] == "SCP_ACTION")
    assert "DenyIdentityAndKeyCreation" in f["evidence"] and "iam:CreateOpenIDConnectProvider" in f["evidence"] and "kms:CreateKey" in f["evidence"]
    assert "2 of 7" in f["evidence"] and f["owner"] == "customer action"


def test_scp_fix_exempts_only_the_installer_role():
    rev = review("regulated-bank")
    assert "- byoc-installer" in rev["proposed"]["document"] and "- org-admin" in rev["proposed"]["document"]


def test_region_fix_picks_a_region_both_allowed_and_supported():
    f = next(x for x in review("regulated-bank")["findings"] if x["code"] == "REGION")
    assert f["patch"] == [("install.region", "us-east-2")]


def test_egress_wildcard_covers_regional_sts_but_not_the_control_domain():
    f = next(x for x in review("regulated-bank")["findings"] if x["code"] == "EGRESS")
    assert "control.vendor.example" in f["evidence"] and "sts." not in f["evidence"] and "1 of 3" in f["evidence"]


def test_tls_inspection_is_not_raised_without_inspection_or_with_a_bypass():
    assert "TLS_INSPECTION" not in codes("older-release")
    text = SCENARIOS["regulated-bank"].text.replace("tls_inspection: true", "tls_inspection: true, bypass: [control.vendor.example]")
    assert "TLS_INSPECTION" not in [f["code"] for f in engine.review(text)["findings"]]


def test_private_endpoints_only_matter_without_nat():
    f = next(x for x in review("regulated-bank")["findings"] if x["code"] == "PRIVATE_ENDPOINTS")
    assert "ecr.api, ecr.dkr" in f["evidence"] and "2 of 4" in f["evidence"]
    assert "PRIVATE_ENDPOINTS" not in codes("older-release")


def test_old_cluster_is_a_customer_action_and_old_release_an_install_change():
    k = next(x for x in review("regulated-bank")["findings"] if x["code"] == "K8S_VERSION")
    s = next(x for x in review("older-release")["findings"] if x["code"] == "RELEASE_SKEW")
    assert k["owner"] == "customer action" and "1.28" in k["fix"]
    assert s["owner"] == "install config" and "2 minor releases behind" in s["evidence"] and s["patch"] == [("install.release", "2.7")]


def test_newer_cluster_is_fixed_by_a_release_that_supports_it():
    text = SCENARIOS["prepared-account"].text.replace('k8s_version: "1.30"', 'k8s_version: "1.32"')
    f = engine.review(text)["findings"]
    assert [x["code"] for x in f] == ["K8S_VERSION"] and "No release inside the skew limit supports 1.32" in f[0]["fix"] and f[0]["patch"] == []
    assert f[0]["verified"] is False


def test_prepared_account_passes_every_check():
    r = review("prepared-account")
    assert r["ready"] and r["findings"] == [] and all(c["status"] == "pass" for c in r["checks"])


@pytest.mark.parametrize("sid", list(SCENARIOS))
def test_proposed_fixes_leave_nothing_and_each_is_verified(sid):
    r = review(sid)
    assert r["proposed"]["ready"] and r["proposed"]["findings_left"] == []
    assert all(f["verified"] for f in r["findings"])


def test_ledger_is_hash_chained_read_only_and_covers_every_check():
    r = review("regulated-bank")
    assert len(r["ledger"]) == len(r["checks"]) == 9
    assert r["credential"]["writes_allowed"] == 0 and r["credential"]["ttl_minutes"] == 15
    for prev, cur in zip(r["ledger"], r["ledger"][1:], strict=False):
        assert cur["prev"] == prev["hash"]
    assert all(e["action"].split(":")[1].startswith(("List", "Describe", "Get")) for e in r["ledger"])


@pytest.mark.parametrize("bad", ["", "- a", "install: x", "install: {region: a}\naccount: {}", "{", "install: {release: x, region: a, k8s_version: '1.2', installer_role: r}\naccount: {}"])
def test_bad_documents_are_refused(bad):
    with pytest.raises(PreflightError):
        parse(bad)
