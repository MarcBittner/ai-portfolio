import pytest

from netchange import evaluate as ev
from netchange import triage as tg


@pytest.mark.parametrize("cid", sorted(tg.CASES))
def test_each_case_has_exactly_the_labelled_cause(cid):
    c = tg.CASES[cid]
    res = tg.investigate(c)
    assert res["cause"] == c["label"]
    assert [h["id"] for h in res["hypotheses"] if h["verdict"] == "supported"] == [c["label"]]


@pytest.mark.parametrize("cid", sorted(tg.CASES))
def test_every_evidence_reference_resolves(cid):
    c = tg.CASES[cid]
    res = tg.investigate(c)
    refs = res["evidence"] + [e for h in res["hypotheses"] for e in h["evidence"]] + [e for s in res["steps"] for e in s["evidence"]]
    assert refs and all(tg.resolve(c, r) for r in refs)
    assert tg.resolve(c, "log:999") is None and tg.resolve(c, "metric:nope") is None


@pytest.mark.parametrize("cid", ["noise-a", "noise-b", "expected_maintenance-a", "expected_maintenance-b"])
def test_false_alarms_produce_no_action(cid):
    assert tg.investigate(tg.CASES[cid])["action"] is None


def test_real_faults_propose_a_mutating_action():
    for cid in ("optic_degraded-a", "fiber_path-b", "congestion-a", "mtu_mismatch-a"):
        assert tg.investigate(tg.CASES[cid])["action"]["mutating"] is True


def test_optic_case_drafts_a_change_for_the_same_link():
    res = tg.investigate(tg.CASES["optic_degraded-a"])
    assert res["draft_change"]["targets"] == ["leaf1-spine2"]


def test_parser_reads_all_four_vendor_formats_and_skips_noise():
    c = tg.build_case("optic_degraded", "a")
    p = tg.parse_logs(c["logs"])
    assert p["unparsed"] >= 3
    assert {e["state"] for e in p["events"]} == {"up", "down"}
    for kind, variant in (("optic_degraded", "b"), ("fiber_path", "a"), ("fiber_path", "b")):
        cc = tg.build_case(kind, variant)
        evs = tg.parse_logs(cc["logs"])["events"]
        assert {e["port"] for e in evs if e["device"] == cc["leaf"]} == {tg.fb.LINKS[cc["link"]]["leaf_port"]}


def test_unknown_when_nothing_is_supported():
    c = {**tg.CASES["noise-a"], "metrics": {**tg.CASES["noise-a"]["metrics"], "crc_per_min": [0, 0, 8, 0, 0, 0]}}
    res = tg.investigate(c)
    assert res["cause"] == "unknown" and res["action"] is None


def test_eval_gate_passes_offline():
    r = ev.run()
    assert r["gate"] == "PASS" and r["triage"]["accuracy"] == "12/12"


def test_findings_describe_each_cause_in_plain_words():
    assert any("transmitter is weak" in f for f in tg.findings(tg.CASES["optic_degraded-a"]))
    assert any("received power is LOW" in f for f in tg.findings(tg.CASES["fiber_path-a"]))
    assert any("planned change is running" in f for f in tg.findings(tg.CASES["expected_maintenance-a"]))
    assert any("ended 24 minutes ago" in f for f in tg.findings(tg.CASES["mtu_mismatch-a"]))
    assert any("saturated" in f for f in tg.findings(tg.CASES["congestion-a"]))
