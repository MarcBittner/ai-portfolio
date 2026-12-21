from fastapi.testclient import TestClient

from msfd import placement, standards, upgrade
from msfd.api import app
from msfd.model import sample_requests
from msfd.render import manifests

S = sample_requests()
client = TestClient(app)


def ids(req):
    return {f["id"] for f in standards.check(req)}


def test_orders_db_fails_five_standards():
    assert ids(S["orders-db"]) == {"S1", "S2", "S3", "S4", "S5"}


def test_clean_service_passes():
    assert ids(S["search-meta"]) == set()


def test_operator_range_blocks_old_cluster():
    assert "S6" not in ids(dict(S["session-cache"], cluster="region-b-prod"))
    assert "S6" in ids(dict(S["session-cache"], cluster="region-c-edge"))


def test_fix_clears_findings_and_never_lowers_replicas():
    fixed = standards.apply_fixes(S["orders-db"])
    assert ids(fixed) == set()
    assert fixed["replicas"] >= S["orders-db"]["replicas"]
    assert fixed["version"] == "17"


def test_capacity_check_catches_oversize():
    big = dict(S["search-meta"], plan="large", replicas=9, cluster="region-c-edge")
    assert "S7" in ids(big)
    assert placement.best_cluster(big) is None


def test_audit_improves_monotonically():
    base = standards.audit(list(S.values()), [])
    some = standards.audit(list(S.values()), ["S2", "S3"])
    full = standards.audit(list(S.values()), [s["id"] for s in standards.STANDARDS])
    assert base["conformance_pct"] < some["conformance_pct"] < full["conformance_pct"] == 100.0
    assert full["clean"] == len(S)


def test_upgrade_blocks_on_single_replica_and_passes_when_adopted():
    fleet = list(S.values())
    p = upgrade.plan("region-a-prod", "1.30", fleet)
    assert p["blocked"] and any("orders-db" in b for b in p["blocks"])
    fixed = [standards.apply_fixes(r, ["S1"]) for r in fleet]
    assert not upgrade.plan("region-a-prod", "1.30", fixed)["blocked"]


def test_upgrade_blocks_when_operator_too_old_and_skip():
    p = upgrade.plan("region-c-edge", "1.32", list(S.values()))
    assert p["blocked"] and any("operator first" in b for b in p["blocks"])
    assert upgrade.plan("region-a-prod", "1.31", list(S.values()))["blocked"]


def test_upgrade_waves_cover_all_nodes():
    p = upgrade.plan("region-b-prod", "1.31", list(S.values()))
    assert not p["blocked"] and sum(w["nodes"] for w in p["waves"]) == 8


def test_manifest_has_pdb_and_policy():
    m = manifests(standards.apply_fixes(S["orders-db"]))
    assert "kind: PostgresCluster" in m and "PodDisruptionBudget" in m and "cluster-internal" in m


def test_api_roundtrip():
    assert client.get("/health").status_code == 200
    r = client.post("/api/fix", json=S["orders-db"]).json()
    assert r["findings"] == [] and r["price"]["total"] > 0
    bad = dict(S["orders-db"], component="nope")
    assert client.post("/api/check", json=bad).status_code == 422
    assert client.post("/api/audit", json={"adopt": ["S1"]}).json()["conformance_pct"] > 0
    assert client.post("/api/upgrade", json={"cluster": "region-b-prod", "target": "1.31"}).json()["blocked"] is False


def test_moved_services_free_the_cluster_for_upgrade():
    fleet = [standards.apply_fixes(r) for r in S.values()]
    p = upgrade.plan("region-c-edge", "1.32", fleet)
    assert not p["blocked"] and p["services"] == [r["name"] for r in fleet if r["cluster"] == "region-c-edge"]
