from ipaddress import IPv4Address

import pytest
from fastapi.testclient import TestClient

from fwbench import engine
from fwbench.api import app
from fwbench.lab import CASES, DEVICES
from fwbench.model import Flow
from fwbench.parsers import PARSERS

client = TestClient(app)
CONFIGS = {vendor: config for vendor, (_, config) in DEVICES.items()}


def flow(src, dst, port, proto="tcp"):
    return Flow(IPv4Address(src), IPv4Address(dst), proto, port)


def statuses(vendor, config):
    out = client.post("/api/run", json={"configs": {vendor: config}}).json()[vendor]
    return {r["name"]: r["status"] for r in out["results"]}, out


def test_lab_results():
    for vendor, config in CONFIGS.items():
        got, _ = statuses(vendor, config)
        bad = {name: s for name, s in got.items() if s != "pass"}
        expected = {
            "cisco-asa": {"Quarantined laptop to portal": "fail"},
            "check-point": {"Staff straight to database": "check"},
        }.get(vendor, {})
        assert bad == expected, vendor
        assert len(got) == len(CASES)


def test_shadow_is_found_and_moving_the_line_fixes_it():
    _, out = statuses("cisco-asa", CONFIGS["cisco-asa"])
    (finding,) = [f for f in out["findings"] if f["kind"] == "overlap"]
    rows = CONFIGS["cisco-asa"].split("\n")
    moved = rows.pop(finding["line"] - 1)
    rows.insert(finding["by_line"] - 1, moved)
    got, fixed = statuses("cisco-asa", "\n".join(rows))
    assert set(got.values()) == {"pass"}
    assert not fixed["findings"]


@pytest.mark.parametrize(
    "vendor,line",
    [
        ("cisco-asa", "access-list OUTSIDE_IN extended permit object-group SVC any any"),
        ("cisco-asa", "access-list OUTSIDE_IN extended permit tcp object NOPE any eq 443"),
        ("juniper-srx", "set security policies from-zone a to-zone b policy quarantine match dynamic-application junos:SSH"),
        ("palo-alto", 'set rulebase security rules "quarantine" source-user alice'),
        ("check-point", "mgmt_cli add access-rule layer Network name x source NOPE action Accept"),
    ],
)
def test_what_cannot_be_evaluated_is_reported_never_dropped(vendor, line):
    policy = PARSERS[vendor](CONFIGS[vendor] + "\n" + line)
    assert any(rule.unknown for rule in policy.rules)


def test_unreadable_rule_above_the_decision_casts_doubt():
    bad = "access-list OUTSIDE_IN extended permit object-group SVC any any\n"
    policy = PARSERS["cisco-asa"](bad + CONFIGS["cisco-asa"])
    decision = engine.decide(policy, flow("10.30.7.7", "10.50.1.10", 443))
    assert decision["action"] == "deny"
    assert engine.status(decision, "deny") == "check"


def test_fully_shadowed_rule():
    config = "access-list A extended permit ip any any\naccess-list A extended deny tcp any host 10.0.0.1 eq 22"
    (found,) = engine.rule_order(PARSERS["cisco-asa"](config))
    assert found["kind"] == "shadowed" and found["by_line"] == 1


def test_disabled_rules_do_not_match():
    off = 'set rulebase security rules "quarantine" disabled yes'
    policy = PARSERS["palo-alto"](CONFIGS["palo-alto"] + off)
    assert engine.decide(policy, flow("10.20.66.6", "10.50.1.10", 443))["action"] == "permit"


def test_garbage_does_not_raise():
    junk = 'set\nobject network\n port-object eq x\nmgmt_cli add\n"\naccess-list A\nset rulebase security rules'
    for parse in PARSERS.values():
        parse(junk)


def test_capture_line():
    got = engine.read_capture("IP 10.20.66.6.50514 > 10.50.1.10.443: Flags [S], length 0")
    assert got == flow("10.20.66.6", "10.50.1.10", 443)
    with pytest.raises(ValueError):
        engine.read_capture("hello")


def test_trace_note_and_limits():
    body = {"configs": CONFIGS, "capture": "IP 10.20.66.6.50514 > 10.50.1.10.443: Flags [S]"}
    devices = client.post("/api/trace", json=body).json()["devices"]
    assert devices["cisco-asa"]["action"] == "permit"
    assert devices["juniper-srx"]["action"] == "deny"
    assert client.post("/api/trace", json={"configs": {}, "src": "x", "dst": "y"}).status_code == 422
    note = client.post("/api/note", json={"vendor": "cisco-asa", "config": CONFIGS["cisco-asa"]}).json()["note"]
    assert "partly undone" in note and "Quarantined laptop" in note
    assert client.post("/api/run", json={"configs": {"cisco-asa": "x" * 20_001}}).status_code == 413
    assert client.post("/api/run", json={"configs": {"nope": ""}}).status_code == 404
    assert client.get("/").status_code == 200
    assert client.get("/health").json() == {"status": "ok"}
