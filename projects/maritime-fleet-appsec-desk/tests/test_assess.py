import pytest

from mfad import assess, guard
from mfad import target as tm


def test_greybox_matrix_and_violations():
    t = tm.Target()
    g = guard.Guard()
    gb = assess.greybox(t, g)
    assert len(gb["tests"]) == 11
    assert gb["violations"] == 3
    bad = [x for x in gb["tests"] if not x["ok"]]
    assert {x["request"] for x in bad} == {"GET /voyages/VY-2001", "GET /voyages/VY-1001", "POST /fleet/commands"}
    controls = [x for x in gb["tests"] if x["expected"] == "allow"]
    assert controls and all(x["ok"] for x in controls)
    assert {x["class"] for x in gb["items"]} == {"missing_object_authz", "command_authz"}


def test_blackbox_probes_all_confirmed_with_controls():
    t = tm.Target()
    g = guard.Guard()
    bb = assess.blackbox(t, g)
    positive = [p for p in bb["probes"] if p["class"] != "decoy"]
    assert len(positive) == 8 and all(p["confirmed"] for p in positive)
    assert len(bb["cleared"]) == 4
    for p in positive:
        assert p["control_status"] is not None and p["control"] != ""
        assert p["status"] in (200, 400) and p["evidence"]
    assert {i["class"] for i in bb["items"]} == {
        "sql_injection", "path_traversal", "ssrf", "missing_object_authz", "command_authz",
        "command_replay", "debug_endpoint", "unsafe_deserialization"}
    for item in bb["items"]:
        assert item["source"] == "blackbox" and item["evidence"] and item["curl"].startswith("curl ")


def test_run_returns_consolidated_and_merged_findings():
    r = assess.run()
    assert r["stopped"] is False
    assert r["requests_used"] == 36 and r["budget"] == guard.DEFAULT_BUDGET
    assert len(r["greybox"]["tests"]) == 11
    assert len(r["findings"]) == 8
    assert len(r["merged"]) == 13
    corroborated = {f["class"] for f in r["merged"] if f["corroborated"]}
    assert corroborated == {"sql_injection", "path_traversal", "ssrf", "unsafe_deserialization",
                            "missing_object_authz", "command_authz"}
    bola = next(f for f in r["merged"] if f["class"] == "missing_object_authz")
    assert set(bola["sources"]) == {"whitebox", "blackbox", "greybox"}
    assert len(bola["whitebox"]) == 1 and len(bola["assessment"]) == 2
    assert {f["id"] for f in r["merged"]} == {f"MF-{i:02d}" for i in range(1, 14)}


def test_kill_switch_stops_the_run():
    r = assess.run(stopped=True)
    assert r["stopped"] is True and "kill switch" in r["reason"]
    assert r["requests_used"] == 0 and r["probes"] == [] and r["merged"] == []


def test_guard_scope_and_budget():
    g = guard.Guard(budget=2)
    t = tm.Target()
    with pytest.raises(guard.Refused) as e:
        g.call(t, "GET", "/health", host="https://metadata.example")
    assert "outside the assessment scope" in str(e.value)
    with pytest.raises(guard.Refused):
        g.call(t, "DELETE", "/health")
    with pytest.raises(guard.Refused):
        g.call(t, "GET", "/not-a-route")
    g.call(t, "GET", "/health")
    g.call(t, "GET", "/health")
    with pytest.raises(guard.Refused) as e:
        g.call(t, "GET", "/health")
    assert "budget" in str(e.value)
    g2 = guard.Guard()
    g2.stopped = True
    with pytest.raises(guard.Refused) as e:
        g2.call(t, "GET", "/health")
    assert "kill switch" in str(e.value)


def test_scope_probe_allows_bundled_target_and_refuses_other_hosts():
    t = tm.Target()
    denied = guard.scope_probe("GET", "/latest/meta-data/", "https://metadata.example", t)
    assert denied["allowed"] is False and "outside the assessment scope" in denied["reason"]
    allowed = guard.scope_probe("GET", "/voyages/active", "fleet-target.internal", t)
    assert allowed["allowed"] is True and allowed["status"] == 200
    assert guard.scope_probe("GET", "/unknown", "fleet-target.internal", t)["allowed"] is False


def test_assess_findings_carry_cvss_and_sources():
    r = assess.run()
    for f in r["findings"]:
        assert f["cvss"].startswith("CVSS:3.1/") and f["score"] > 0
        assert f["sources"] and all(e["source"] in ("blackbox", "greybox") for e in f["entries"])
        assert f["entries"] and all(e["evidence"] for e in f["entries"])
