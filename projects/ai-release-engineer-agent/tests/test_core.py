import pytest

from releng.data import content_hash, load
from releng.detect import advisories_for, detect, latest_satisfying
from releng.planner import Session, blast_radius, lock_check, plan
from releng.versions import affected, is_major_bump, satisfies


def test_version_specs():
    assert satisfies("=1.2.3", "1.2.3") and not satisfies("=1.2.3", "1.2.4")
    assert satisfies(">=0.110", "0.115.2") and not satisfies(">=0.110", "0.99")
    assert satisfies("^3.2.0", "3.9.0") and not satisfies("^3.2.0", "4.0.0")
    assert satisfies("~5.31.0", "5.31.9") and not satisfies("~5.31.0", "5.32.0")
    assert satisfies("*", "0.0.1")
    with pytest.raises(ValueError):
        satisfies("<1.0", "0.5")


def test_affected_range_edges():
    assert affected("0", "3.0.9", "3.0.8")
    assert not affected("0", "3.0.9", "3.0.9")
    assert not affected("18.0.0", "18.1.0", "17.2.0")
    assert affected("18.0.0", "18.1.0", "18.0.5")
    assert is_major_bump("3.2.0", "4.0.0") and not is_major_bump("3.0.7", "3.1.0")


def test_seed_findings_exact():
    got = {(f["id"], f["pkg"]) for f in detect(load())}
    assert got == {("vuln-direct", "tlskit"), ("vuln-transitive", "zstream"),
                   ("unpinned", "api-server"), ("hash-mismatch", "pg-driver"),
                   ("no-provenance", "web-ui")}


def test_decoys_not_flagged():
    env = load()
    for n in ("tf-aws-provider", "h11-lite", "ng-runtime"):
        assert advisories_for(env, n) == []


def test_evidence_numbers_computed():
    env = load()
    by = {f["pkg"]: f for f in detect(env)}
    assert "6 packages rebuild" in by["zstream"]["evidence"]
    assert "4 packages rebuild" in by["tlskit"]["evidence"]
    assert latest_satisfying(env, "api-server") == "0.115.2"
    assert content_hash("pg-driver", "3.1.2")[:12] in by["pg-driver"]["evidence"]


def test_dependents_closure():
    env = load()
    assert env.dependents("tlskit") == {"cli-core", "libpq-nix", "pg-driver", "api-server"}
    assert env.dependents("zstream") == {"cli-core", "tlskit", "asgi-kit", "pg-driver",
                                         "libpq-nix", "api-server"}
    assert env.dependents("api-server") == set()


def test_plan_shape_and_gate_numbers():
    ch = {c.id: c for c in plan(load())}
    assert [c.title.split()[0] for c in ch.values()] == [
        "Upgrade", "Rebuild", "Upgrade", "Pin", "Re-fetch"]
    zs = next(c for c in ch.values() if "zstream" in c.title)
    assert (zs.blast["changed"], zs.blast["rebuilt"], zs.blast["pct"]) == (1, 6, 50.0)
    assert all(c.blast["ok"] and not c.blocked for c in ch.values())


def test_plan_clears_everything():
    s = Session()
    s.analyze()
    for c in list(s.changes):
        s.approve(c)
        s.apply(c)
    assert detect(s.env) == []
    assert s.env.pkgs["tlskit"].version == "3.0.9"
    assert s.env.pkgs["api-server"].spec == "=0.112.0"


def test_lock_check_rejects_unattested_and_wrong_hash():
    env = load()
    bad = [{"pkg": "zstream", "field": "version", "from": "1.3.4", "to": "2.0.0"},
           {"pkg": "zstream", "field": "hash", "from": "x", "to": "deadbeef"}]
    rows = lock_check(env, bad)
    assert not rows[0]["ok"]
    assert any("no signed attestation" in w for w in rows[0]["why"])
    assert any("reproducible" in w for w in rows[0]["why"])


def test_upgrade_everything_blocked_by_gate_and_lockfile():
    s = Session()
    c = s.propose(list(s.env.pkgs))
    assert not c.blast["ok"]
    assert c.blast["changed"] == 5 and c.blast["majors"] >= 2
    assert any("zstream" in b and "attestation" in b for b in c.blocked)
    with pytest.raises(PermissionError, match="blocked"):
        s.approve(c.id)


def test_blast_ignores_spec_only_change():
    env = load()
    b = blast_radius(env, [{"pkg": "api-server", "field": "spec", "from": "a", "to": "b"}])
    assert (b["changed"], b["rebuilt"]) == (1, 0)
