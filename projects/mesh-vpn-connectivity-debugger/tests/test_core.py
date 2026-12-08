from meshdebug import artifacts as A
from meshdebug.data import get
from meshdebug.diagnose import diagnose, goroutine_growth, parse_lines
from meshdebug.netcheck import parse


def test_netcheck_parse_nat_kinds():
    h = parse(get("harbor")["netchecks"]["depot-ny-gw"])
    assert h["nat"] == "hard" and h["public_endpoint"] == "203.0.113.10:41200" and h["nearest_derp"] == "nyc"
    assert parse(get("kestrel")["netchecks"]["kes-subnet-01"])["nat"] == "easy"
    assert parse("Report:\n\t* UDP: false")["nat"] == "udp_blocked"
    assert parse("nothing")["nat"] == "unknown"


def test_harbor_relay_with_hard_nat_on_both_sites():
    c = get("harbor")
    d = diagnose(A.case_log(c), c["netchecks"])
    assert d["cause"] == "relay_fallback" and "cannot hole-punch" in d["detail"]
    assert {r["cause"] for r in d["ruled_out"]} == {"product_bug", "acl_deny", "dns", "udp_blocked"}


def test_relay_fix_ready_and_mutations_blocked():
    c = get("harbor")
    r = A.build(c)
    assert r["validation"]["ready"] and r["draft"]["proto"] == "udp" and r["draft"]["external_port"] == 41641
    d = r["diagnosis"]
    for mut in ({"proto": "tcp"}, {"external_port": 41999}, {"internal_ip": "192.168.99.9"}, {"external_port": True}):
        assert not A.validate_relay_fix(c, d, {**r["draft"], **mut})["ready"]


def test_acl_simulator_and_validator():
    c = get("alder")
    assert A.allowed(c, c["acl"]["grants"], "app-01", "pg-primary", 5432)
    assert not A.allowed(c, c["acl"]["grants"], "bi-laptop-ana", "pg-primary", 5432)
    r = A.build(c)
    assert r["validation"]["ready"] and r["draft"] == {"src": ["ana@alder.example"], "dst": ["tag:db"], "ports": [5432]}
    wide = A.validate_grant(c, {"src": ["*"], "dst": ["tag:db"], "ports": [5432]})
    assert not wide["ready"] and "no wildcard in the grant" in wide["failing"]
    contractor = A.validate_grant(c, {"src": ["sam@contractor.example"], "dst": ["tag:db"], "ports": [5432]})
    assert "every protected flow is still denied" in contractor["failing"]
    assert "every dropped flow in the logs is now allowed" in A.validate_grant(
        c, {"src": ["ana@alder.example"], "dst": ["tag:db"], "ports": [80]})["failing"]


def test_kestrel_is_blocked_until_baseline_arrives():
    c = get("kestrel")
    first = A.build(c)
    assert first["diagnosis"]["cause"] == "product_bug" and not first["validation"]["ready"]
    assert first["validation"]["failing"] == ["version matrix shows a bad version and a working baseline"]
    assert "kes-subnet-03" not in first["draft"]["ask_customer"] and "1.78.4" in first["draft"]["ask_customer"]
    second = A.build(c, followup=True)
    b = second["draft"]
    assert second["validation"]["ready"] and b["workaround"] == "pin affected nodes to 1.78.4"
    assert b["impact"]["affected"] == ["kes-subnet-01", "kes-subnet-02", "kes-subnet-04"] and len(b["impact"]["of"]) == 4
    assert b["proposed_team"] == "relay client (DERP) team" and b["pprof"]["share"] == 0.89
    assert all(e["node_id"] and e["ts"] for e in b["evidence"])


def test_goroutine_growth_needs_monotone_five_fold():
    lines = parse_lines("\n".join(f"2026-12-01T1{i}:00:00Z n1 runtime: goroutines={v}" for i, v in enumerate([100, 600, 300])))
    assert not goroutine_growth(lines)["leaking"]
    lines = parse_lines("\n".join(f"2026-12-01T1{i}:00:00Z n1 runtime: goroutines={v}" for i, v in enumerate([100, 300, 700])))
    assert "n1" in goroutine_growth(lines)["leaking"]


def test_unknown_log_is_inconclusive_and_priority_is_fixed():
    assert diagnose("hello world")["cause"] == "inconclusive"
    both = "2026-12-01T10:00:00Z a magicsock: relaying via DERP(nyc)\n2026-12-01T10:00:01Z a dns: NXDOMAIN x"
    assert diagnose(both)["cause"] == "dns"
