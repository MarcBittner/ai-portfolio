import pytest
from fastapi.testclient import TestClient

from fleetdesk.api import app
from fleetdesk.fleet import check_fleet
from fleetdesk.iac import BadRepo, plan_change
from fleetdesk.org import check_org
from fleetdesk.samples import FLEET, ORG, REPO

c = TestClient(app)


def kinds(fs):
    return {f["kind"] for f in fs}


def test_health():
    assert c.get("/health").json() == {"status": "ok"}


def test_fleet_flags_prod_us_east_only_where_broken():
    fs = check_fleet(FLEET)
    by = {f["cluster"] for f in fs if f["severity"] == "high"}
    assert by == {"eks-prod-us-east-1"}
    areas = {f["area"] for f in fs}
    assert {"karpenter", "cilium", "argocd"} <= areas


def test_clean_cluster_has_no_high_findings():
    clean = {"clusters": [FLEET["clusters"][2]]}
    assert not [f for f in check_fleet(clean) if f["severity"] == "high"]


def test_org_overlap_and_one_way_route():
    k = kinds(check_org(ORG))
    assert {"cidr-overlap", "missing-route", "no-path", "trust", "scp"} <= k


def test_org_wildcard_trust_and_external_id():
    msgs = [f["message"] for f in check_org(ORG)]
    assert any("break-glass trusts any principal" in m for m in msgs)
    assert any("vendor-metrics" in m and "ExternalId" in m for m in msgs)


def test_shared_module_change_hits_three_units_and_warns():
    r = plan_change(REPO, ["modules/eks-cluster/karpenter.tf"])
    assert r["plan_on_pr"] == ["dev/us-west-2/eks", "prod/eu-west-1/eks", "prod/us-east-1/eks"]
    assert any("used by 3 units" in n["message"] and "dev/us-west-2" in n["message"] for n in r["notes"])


def test_vpc_change_orders_dependencies_and_holds_stateful_for_a_human():
    r = plan_change(REPO, ["prod/us-east-1/vpc/terragrunt.hcl"])
    assert r["plan_on_pr"][0] == "prod/us-east-1/vpc"
    assert "prod/us-east-1/rds-metadata" in r["needs_human_apply"]
    assert "prod/us-east-1/rds-metadata" not in r["apply_on_merge"]
    assert "dev/us-west-2/vpc" in r["skipped"]


def test_locked_state_is_called_out_not_unlocked():
    r = plan_change(REPO, ["prod/eu-west-1/vpc/terragrunt.hcl"])
    assert any("locked" in n["message"] for n in r["notes"])


def test_docs_only_plans_nothing():
    r = plan_change(REPO, ["README.md"])
    assert r["plan_on_pr"] == [] and r["ci_minutes_saved_pct"] == 100


def test_cycle_rejected():
    repo = {"units": [{"path": "a", "deps": ["b"]}, {"path": "b", "deps": ["a"]}]}
    with pytest.raises(BadRepo):
        plan_change(repo, ["a/x"])


def test_api_bad_input_is_422():
    assert c.post("/api/iac", json={"data": {"units": [{"path": "a", "deps": ["zz"]}]}, "changed": ["a/x"]}).status_code == 422
    assert c.post("/api/fleet", json={"data": {"clusters": [{}]}}).status_code == 422
