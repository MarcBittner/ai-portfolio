import pytest

from netreview import checks as c
from netreview import netfilter as nf
from netreview.data import SCENARIOS, build


def review(name):
    sc = SCENARIOS[name]
    cfg = nf.parse(sc.config)
    results = c.run_intents(cfg)
    return sc, cfg, results, c.evaluate(cfg, results)


@pytest.mark.parametrize("name", list(SCENARIOS))
def test_every_scenario_matches_its_answer_key(name):
    sc, _, _, found = review(name)
    assert {f.key for f in found} == set(sc.key)


@pytest.mark.parametrize("name", list(SCENARIOS))
def test_every_evidence_line_resolves_to_its_text(name):
    _, cfg, _, found = review(name)
    for f in found:
        assert f.evidence
        for e in f.evidence:
            assert e["text"] and cfg.text_at(e["line"]).strip() == e["text"]


def test_clean_baseline_has_no_findings_and_all_flows_hold():
    _, _, results, found = review("clean-baseline")
    assert found == [] and all(r["ok"] for r in results) and len(results) == 8


def test_noisy_alert_stays_below_the_threshold():
    _, cfg, _, found = review("noisy-alert")
    assert cfg.sysctl[c.CT_COUNT_KEY][0] / cfg.sysctl[c.CT_MAX_KEY][0] > 0.7 and found == []


def test_conntrack_threshold_is_80_percent():
    for count, expect in ((52428, 0), (52429, 1)):
        cfg = nf.parse(build(ct_max=65536, ct_count=count))
        assert len(c.evaluate(cfg)) == expect


@pytest.mark.parametrize("name", [n for n, s in SCENARIOS.items() if s.key])
def test_fix_clears_the_finding_and_breaks_nothing(name):
    sc, cfg, results, found = review(name)
    for f in found:
        fix = c.build_fix(sc.config, cfg, f, results)
        assert fix["verified"] and fix["blast"]["regressions"] == []
        again = nf.parse(fix["after_text"])
        if not fix["blast"]["blocked"]:
            assert f.key not in {x.key for x in c.evaluate(again)}


def test_conntrack_fix_over_memory_budget_is_blocked():
    sc, cfg, results, found = review("mixed-small-node")
    fixes = {f.rule_id: c.build_fix(sc.config, cfg, f, results) for f in found}
    assert fixes["NET-CT-001"]["blast"]["blocked"] and fixes["NET-CT-001"]["blast"]["extra_mem_mb"] == 380
    assert not fixes["NET-DNS-001"]["blast"]["blocked"]


def test_conntrack_fix_within_budget_is_not_blocked():
    sc, cfg, results, found = review("conntrack-full")
    fix = c.build_fix(sc.config, cfg, found[0], results)
    assert fix["blast"]["extra_mem_mb"] == 40 and not fix["blast"]["blocked"]
    assert "196608" in fix["diff"][-1]


def test_a_fix_that_breaks_a_working_flow_is_blocked(monkeypatch):
    sc, cfg, results, found = review("dns-egress")
    egress = next(r for r in cfg.tables["filter"]["FORWARD"].rules if r.oif)
    monkeypatch.setattr(c, "make_edits", lambda *_: [{"op": "delete", "line": egress.line, "text": egress.text}])
    fix = c.build_fix(sc.config, cfg, found[0], results)
    assert fix["blast"]["blocked"] and "egress-https" in fix["blast"]["regressions"] and not fix["verified"]


def test_rollback_plan_is_the_exact_inverse():
    sc, cfg, results, found = review("missing-snat")
    plan = c.build_fix(sc.config, cfg, found[0], results)["rollback"]
    assert plan["apply"][0].startswith("iptables -t nat -R POSTROUTING 1 ") and "-o eth0" in plan["apply"][0]
    assert "-o eth1" in plan["rollback"][0]
    assert plan["watchdog"].count("systemd-run") == 1 and plan["revert_after_seconds"] == 300
    assert any(p.startswith("probe egress-https") for p in plan["probes"])
    assert plan["snapshot"][0].startswith("iptables-save >")


def test_moved_rule_undo_restores_original_position():
    sc, cfg, results, found = review("tenant-shadow")
    plan = c.build_fix(sc.config, cfg, found[0], results)["rollback"]
    assert plan["apply"][0].startswith("iptables -t filter -D FORWARD")
    assert plan["apply"][1].startswith("iptables -t filter -A FORWARD")
    assert plan["rollback"][-1].startswith("iptables -t filter -I FORWARD 2 ")


def test_isolation_leak_without_shadow_gets_a_drop_before_the_accept():
    sc, cfg, results, found = review("exposed-database")
    fix = c.build_fix(sc.config, cfg, found[0], results)
    assert found[0].rule_id == "NET-ISO-001" and fix["diff"][-1].endswith("-j DROP")
    assert fix["edits"][0]["op"] == "insert_before" and fix["verified"]


def test_flow_fix_for_external_source_matches_on_interface_not_address():
    sc, cfg, results, found = review("ingress-closed")
    assert "-i eth0 -d 10.244.0.9/32" in c.build_fix(sc.config, cfg, found[0], results)["diff"][-1]


def test_missing_masquerade_rule_gets_a_new_one():
    text = build(masq=None)
    cfg = nf.parse(text)
    results = c.run_intents(cfg)
    f = c.evaluate(cfg, results)[0]
    fix = c.build_fix(text, cfg, f, results)
    assert f.rule_id == "NET-SNAT-001" and "MASQUERADE" in fix["diff"][-1] and fix["verified"]


def test_priority_orders_isolation_before_conntrack():
    broad = "-A FORWARD -s 10.244.0.0/16 -d 10.244.0.0/16 -j ACCEPT"
    cfg = nf.parse(build(before_jump=broad, ct_max=65536, ct_count=62000))
    assert [f.rule_id for f in c.evaluate(cfg)] == ["NET-SHADOW-001", "NET-CT-001"]
