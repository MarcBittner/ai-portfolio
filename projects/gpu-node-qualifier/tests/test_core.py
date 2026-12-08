import pytest

from gpu_qualify.analyse import analyse_fleet, analyse_node
from gpu_qualify.changes import Store
from gpu_qualify.data import default_fleet
from gpu_qualify.evaluate import run
from gpu_qualify.xid import parse, verdict


def by_node():
    return {n["node"]: n for n in analyse_fleet(default_fleet())["nodes"]}


def test_seeded_classes_exact():
    r = by_node()
    assert r["n03"]["classes"] == ["fallen_off_bus"] and r["n03"]["findings"][0]["gpu"] == 5
    assert r["n05"]["classes"] == ["ecc_failing"]
    assert r["n06"]["classes"] == ["nvlink_degraded"]
    assert r["n02"]["classes"] == ["image_drift"]
    assert r["n07"]["classes"] == ["thermal_throttle"]


def test_decoys_not_flagged():
    r = by_node()
    assert r["n04"]["classes"] == ["healthy"] and "corrected single-bit" in r["n04"]["notes"][0]
    assert r["n08"]["classes"] == ["healthy"] and "application-level" in r["n08"]["notes"][0]


def test_evidence_quotes_numbers():
    f = by_node()["n06"]["findings"][0]
    assert "4=18400" in f["evidence"][0] and "211" in f["evidence"][1]
    d = by_node()["n02"]["findings"][0]
    assert any("driver: node 550.54.15, manifest 550.90.07" in e for e in d["evidence"])


def test_xid_decoder():
    ev = parse("NVRM: Xid (PCI:0000:41:00): 79, GPU has fallen off the bus.")
    assert verdict(ev)["cause"] == "hardware"
    app = parse("NVRM: Xid (PCI:0000:41:00): 13, Graphics Exception")
    assert verdict(app)["cause"] == "application_or_benign"
    assert verdict(parse("nothing here"))["cause"] == "inconclusive"
    assert verdict(parse("NVRM: Xid (PCI:0000:41:00): 999, x"))["cause"] == "inconclusive"


def test_apply_needs_approval_and_blast_limit():
    s = Store()
    c = s.propose("rma", ["n03"], "x")
    with pytest.raises(PermissionError):
        s.apply(c["id"])
    s.decide(c["id"], True, "t")
    assert s.apply(c["id"])["status"] == "applied (simulated)"
    assert s.node("n03")["state"] == "drained"
    big = s.propose("drain", ["n01", "n02", "n04", "n05"], "rack")
    assert big["status"] == "blocked" and not big["blast"]["allowed"]
    with pytest.raises(ValueError):
        s.decide(big["id"], True, "t")


def test_blast_counts_already_drained():
    s = Store()
    for nid in ("n01", "n02", "n03"):
        c = s.propose("drain", [nid], nid)
        s.decide(c["id"], True, "t")
        s.apply(c["id"])
    assert s.propose("drain", ["n04"], "n04")["status"] == "blocked"


def test_eval_gate_and_known_misses():
    r = run()
    assert r["gate_pass"] and r["generated"]["wrong_count"] == 0
    assert all(h["got"] == ["healthy"] for h in r["hard"])


def test_single_node_analysis_pure():
    n = default_fleet()["nodes"][0]
    assert analyse_node(n)["classes"] == ["healthy"]
