import pytest

from fadp import actions, cases
from fadp.detect import FLAG_AT, best_period, detect_all
from fadp.evaluate import run
from fadp.generate import build
from fadp.policy import recommend


def host(est, **match):
    return next(ip for ip, t in est["truth"].items() if all(t.get(k) == v for k, v in match.items()))


def test_generation_is_deterministic_and_sampled():
    a, b = build(0, 100), build(0, 100)
    assert a["flows"] == b["flows"]
    assert len(build(0, 4000)["flows"]) < len(a["flows"]) / 3
    assert all(f.pkts >= 1 for f in a["flows"])


def test_rayleigh_finds_the_period_and_rejects_noise():
    ts = [int(17 * k + (k * 7) % 3 - 1) for k in range(1, 60)]
    r, period = best_period(ts)
    assert r > 0.9 and abs(period - 17) < 1
    import random
    rng = random.Random(1)
    assert best_period([rng.randrange(3600) for _ in range(40)])[0] < 0.6


@pytest.mark.parametrize("cls", ["scan", "c2", "spam", "proxy", "ddos"])
def test_each_class_is_detected(cls):
    est = build(0, 100)
    ds = detect_all(0, 100, True)
    found = [ip for ip, t in est["truth"].items() if t["cls"] == cls and ds.get(ip) and ds[ip][0]["cls"] == cls and ds[ip][0]["score"] >= FLAG_AT]
    assert found


def test_registry_holds_back_lookalikes_but_raw_score_stays_high():
    est = build(0, 100)
    for trap in ("verified-mailer", "registered-vpn", "periodic-saas", "authorized-scanner"):
        ip = host(est, trap=trap)
        with_reg, without = detect_all(0, 100, True)[ip][0], detect_all(0, 100, False)[ip][0]
        assert without["score"] >= FLAG_AT > with_reg["score"] and with_reg["suppressed_by"]


def test_bulk_ingest_and_resolver_never_flagged():
    est = build(0, 100)
    ds = detect_all(0, 100, False)
    for trap in ("bulk-ingest", "dns-resolver", "crawler"):
        assert not ds.get(host(est, trap=trap)) or ds[host(est, trap=trap)][0]["score"] < FLAG_AT


def test_sampling_loses_the_slow_c2():
    est = build(0, 100)
    at100 = [ip for ip, ds in detect_all(0, 100, True).items() if est["truth"][ip]["cls"] == "c2" and ds[0]["score"] >= FLAG_AT]
    assert len(at100) >= 2
    est4k = build(0, 4000)
    caught = [ip for ip, ds in detect_all(0, 4000, True).items() if est4k["truth"][ip]["cls"] == "c2" and ds[0]["score"] >= FLAG_AT]
    assert len(caught) < len(at100)


def test_rtbh_refused_on_shared_infrastructure_and_allowed_elsewhere():
    est = build(0, 100)
    shared = host(est, trap="syn-flood")
    plain = host(est, trap="amplification")
    r1 = cases.case(shared)["recommendation"]["actions"]
    r2 = cases.case(plain)["recommendation"]["actions"]
    assert next(a for a in r1 if a["key"] == "rtbh")["refused"]
    assert not next(a for a in r2 if a["key"] == "rtbh")["refused"]
    with pytest.raises(actions.Refused):
        actions.propose("t-guard", cases.case(shared)["recommendation"], f"{shared}:rtbh")


def test_policy_auto_runs_and_human_waits():
    c = cases.case(host(build(0, 100), cls="spam", trap=None))
    rec = c["recommendation"]
    auto = next(a for a in rec["actions"] if a["key"] == "block_smtp")
    assert actions.propose("t-auto", rec, auto["id"])["status"] == "executed (simulated)"
    sus = next(a for a in rec["actions"] if a["key"] == "suspend")
    assert actions.propose("t-auto", rec, sus["id"])["status"] == "proposed"
    with pytest.raises(actions.NotApproved):
        actions.execute("t-auto", sus["id"])
    assert actions.decide("t-auto", sus["id"], True)["status"] == "executed (simulated)"
    assert actions.state("t-auto")["chain_ok"]


def test_audit_chain_detects_tampering():
    c = cases.case(host(build(0, 100), cls="c2", trap=None))
    actions.propose("t-chain", c["recommendation"], c["recommendation"]["actions"][0]["id"])
    st = actions.state("t-chain")
    st["audit"][0]["event"] = "forged"
    assert not actions.verify_chain(st["audit"])


def test_appeal_restores_the_legit_mailer_and_denies_the_spammer():
    est = build(0, 100)
    ok = cases.appeal(host(est, trap="verified-mailer"), 0, 100, "", False)
    assert ok["decision"] == "restore" and ok["delisting_packet"]["ip"]
    no = cases.appeal(host(est, cls="spam", trap=None), 0, 100, "", False)
    assert no["decision"] == "deny" and no["would_change_decision"]


def test_flowspec_text_is_built_by_code_for_the_victim():
    est = build(0, 100)
    ip = host(est, trap="amplification")
    det = detect_all(0, 100, True)[ip][0]
    fs = next(a for a in recommend(ip, det, 0, 100)["actions"] if a["key"] == "flowspec")
    assert f"destination {ip}/32" in fs["config"] and "source-port =123" in fs["config"]


def test_every_evidence_id_resolves():
    q = cases.queue(0, 100)
    for row in q["cases"]:
        for e in cases.case(row["host"])["evidence"]:
            assert cases.resolve(e["id"], 0, 100)["id"] == e["id"]


def test_eval_gate_passes():
    out = run()
    assert out["passed"], out["checks"]
    assert out["without_registry"]["fp"] > 0
