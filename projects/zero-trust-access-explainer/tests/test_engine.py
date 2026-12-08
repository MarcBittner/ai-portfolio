import json

from ztaccess import data, engine


def full(cid, fixes=None):
    return engine.full(data.get(cid, fixes))


def test_clean_customer_is_ready_and_validator_passes():
    out = full("brightloom")
    assert out["status"] == "ready" and out["decision"]["verdict"] == "proceed"
    assert all(c["ok"] for c in out["validation"]["checks"])
    assert out["validation"]["replay"]["preserved"] >= 0.98


def test_broken_customer_diagnosed_as_dns_and_not_ready():
    out = full("kestrel")
    assert out["status"] == "blocked" and out["decision"]["verdict"] == "proceed_after_fix"
    f = [x for x in out["findings"] if x["cause"] == "dns_unresolvable"]
    assert len(f) == 1 and set(f[0]["resources"]) == {"ehr", "pacs", "fileshare"}
    assert f[0]["fix_id"] == "dns:dc-east" and "NXDOMAIN" in f[0]["evidence"][0]


def test_applying_the_fix_makes_the_artifact_ready():
    out = full("kestrel", ["dns:dc-east"])
    assert out["status"] == "ready" and not out["findings"]


def test_deal_breaker_disqualifies_early():
    out = full("aldermoor")
    assert out["decision"]["verdict"] == "disqualify_early" and out["status"] == "blocked"
    assert {f["cause"] for f in out["findings"]} == {"agentless_clients", "protocol_unsupported"}
    unmet = {k["id"] for k in out["criteria"] if not k["met"]}
    assert unmet == {"clients", "protocols"}


def test_validator_reads_the_text_not_the_object():
    c = data.get("brightloom")
    doc = json.loads(engine.generate(c))
    doc["policies"][2]["require"].pop("device")
    out = engine.validate(c, json.dumps(doc))
    assert not out["ready"]
    assert not next(x for x in out["checks"] if x["name"].startswith("sensitive"))["ok"]


def test_validator_rejects_garbage_and_wildcards():
    c = data.get("brightloom")
    assert engine.validate(c, "not json")["ready"] is False
    doc = json.loads(engine.generate(c))
    doc["policies"][0]["groups"] = ["*"]
    out = engine.validate(c, json.dumps(doc))
    assert not next(x for x in out["checks"] if x["name"] == "references resolve")["ok"]
    assert not next(x for x in out["checks"] if x["name"] == "no wildcard grants")["ok"]


def test_default_deny_required():
    c = data.get("brightloom")
    doc = json.loads(engine.generate(c))
    doc["default"] = "allow"
    assert not engine.validate(c, json.dumps(doc))["ready"]


def test_replay_counts_blocked_sessions_with_reason():
    c = data.get("brightloom")
    doc = json.loads(engine.generate(c))
    rep = engine.replay(c, doc)
    assert [b["reason"] for b in rep["blocked"]] == ["no_policy"] and rep["blocked"][0]["sessions"] == 2
    assert rep["total"] == sum(r["sessions"] for r in c["log"])


def test_posture_blocks_sensitive_but_not_standard():
    c = data.get("brightloom")
    doc = json.loads(engine.generate(c))
    contractor = next(u for u in c["users"] if u["group"] == "contractors" and not u["device"]["edr"])
    assert engine.decide_access(doc, contractor, "staging-app") == (True, "allowed")
    platform = next(u for u in c["users"] if u["group"] == "platform")
    platform["device"]["edr"] = False
    assert engine.decide_access(doc, platform, "prod-db") == (False, "posture")


def test_impact_reduces_reach():
    imp = full("brightloom")["validation"]["impact"]
    assert imp["before_pairs"] == imp["users"] * imp["resources"] and imp["after_pairs"] < imp["before_pairs"]


def test_risks_carry_sources():
    for cid in data.customers():
        for r in full(cid)["risks"]:
            assert r["source"] and r["severity"] in {"low", "medium", "high"}
    assert any("single connector" in r["text"] for r in full("kestrel")["risks"])


def test_each_injected_fault_is_found():
    cases = {
        ("probe", ("ci", "refused")): "service_not_listening",
        ("probe", ("k8s-api", "timeout")): "port_blocked",
    }
    for (kind, (rid, mode)), cause in cases.items():
        c = data.mutate(data.get("brightloom"), kind, resource=rid, mode=mode)
        assert cause in {f["cause"] for f in engine.diagnose(c)}


def test_idp_rename_fix_roundtrip():
    c = data.mutate(data.get("brightloom"), "rename_group", group="platform", to="Platform")
    f = next(x for x in engine.diagnose(c) if x["cause"] == "idp_group_mismatch")
    data.apply_fix(c, f["fix_id"])
    assert not [x for x in engine.diagnose(c) if x["cause"] == "idp_group_mismatch"]
