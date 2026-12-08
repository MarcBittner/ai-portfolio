from clusterplan.data import seed
from clusterplan.detect import detect
from clusterplan.model import host_load, monthly_cost, recommend
from clusterplan.planner import Session, blast_radius


def test_seed_load_is_exact():
    load = host_load(seed())
    assert load["host_qps"] == 2100
    assert load["host_objects"] == 522_000
    assert load["etcd_mib"] == 1784.2
    assert load["gpu_quota"] == 108
    assert load["total_pods"] == 1940


def test_cost_constants():
    assert monthly_cost("shared", 0) == 2.77
    assert monthly_cost("vcluster", 700) == round(1.3 * 21.9 + 1.0 * 2.92, 2)
    assert monthly_cost("kamaji", 120) == round((2.9 + 0.18) * 21.9 + 6.5 * 2.92, 2)
    assert monthly_cost("dedicated", 0) == round(12 * 21.9 + 48 * 2.92, 2)


def test_five_findings_seeded():
    ids = sorted(f["id"] for f in detect(seed()))
    assert ids == ["api-saturation", "crd-conflict", "etcd-pressure", "gpu-overcommit",
                   "isolation-breach"]


def test_recommendations():
    rec = {t.name: recommend(t) for t in seed()}
    assert rec["cobalt-health"] == "kamaji"
    assert rec["delta-ci"] == "vcluster"
    assert rec["atlas-training"] == "kamaji"
    assert rec["harbor-internal"] == "shared"


def test_plan_clears_every_finding():
    s = Session()
    s.analyze()
    assert [c.id for c in s.changes.values()] == ["C1", "C2", "C3", "C4"]
    assert s.changes["C1"].resolves == ["api-saturation", "etcd-pressure"]
    for cid in list(s.changes):
        s.approve(cid)
        s.apply(cid)
    assert detect(s.tenants) == []
    assert host_load(s.tenants)["host_qps"] == 1188.0


def test_blast_radius_numbers():
    b = blast_radius(seed(), ["delta-ci"])
    assert (b["pods"], b["pods_pct"], b["ok"]) == (600, 30.9, True)
    big = blast_radius(seed(), [t.name for t in seed()])
    assert not big["ok"] and len(big["reasons"]) == 3
