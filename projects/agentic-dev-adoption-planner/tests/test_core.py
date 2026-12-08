import re

from adoption_planner.adoption import assess
from adoption_planner.arch import plan
from adoption_planner.artifact import build, build_spec, parse, render, validate
from adoption_planner.data import CUSTOMERS
from adoption_planner.diagnose import diagnose
from adoption_planner.extract import extract
from adoption_planner.patterns import mine


def tags(text):
    return {f["tag"] for f in extract([{"id": "x", "who": "w", "text": text}])}


def test_facts_quote_their_sentence():
    for c in CUSTOMERS.values():
        notes = {n["id"]: n["text"] for n in c["notes"]}
        for f in plan(c)["facts"]:
            assert f["quote"] in notes[f["note"]]


def test_architecture_follows_constraints():
    assert plan(CUSTOMERS["larch"])["architecture"]["mode"] == "centralized harness"
    assert plan(CUSTOMERS["tern"])["architecture"]["cloud"] == "azure"
    q = plan(CUSTOMERS["quill"])["architecture"]
    assert q["mode"].startswith("workspace-local") and q["reasons"][0]["tag"] == "scale"


def test_risks_and_tasks_are_sourced():
    p = plan(CUSTOMERS["tern"])
    assert {r["risk"].split(":")[0][:20] for r in p["risks"]}
    assert all(r["source"] in {n["id"] for n in CUSTOMERS["tern"]["notes"]} for r in p["risks"])
    assert any("corporate CA" in t["title"] for t in p["tasks"])


def test_clean_customers_ready_and_broken_blocked():
    assert build(CUSTOMERS["larch"])["status"] == "ready"
    assert build(CUSTOMERS["quill"])["status"] == "ready"
    b = build(CUSTOMERS["tern"])
    assert b["status"] == "blocked" and b["validation"]["failing"] == ["recorded sessions replay cleanly"]
    replay = b["validation"]["checks"][-1]
    assert len(replay["blocked"]) == 14 and "10 of 24" in replay["detail"]


def test_validator_reads_the_text_so_hand_edits_are_caught():
    c = CUSTOMERS["larch"]
    text = render(build_spec(c))
    assert parse(text)["egress_mode"] == "gateway-only"
    for bad in (text.replace("gateway-only", "open"), re.sub(r"audit_sink = .*", "", text),
                text.replace('"secrets-manager"', '"env"')):
        assert not validate(c, bad)["ready"]


def test_tls_ca_bundle_required_when_proxy_inspects():
    c = CUSTOMERS["tern"]
    text = render(build_spec(c))
    res = validate(c, re.sub(r".*extra_ca_bundle.*\n", "", text))
    assert "inspection CA is trusted in workspaces" in res["failing"]


def test_diagnosis_priority_and_inconclusive():
    t = CUSTOMERS["tern"]
    d = diagnose("\n".join(t["logs"]), t["notes"])
    assert d["cause"] == "untrusted_inspection_ca" and d["note"]["id"] == "T2" and d["workaround_lines"] == 2
    assert diagnose("lookup gw: no such host\nx509: certificate signed by unknown authority", [])["cause"] == \
        "untrusted_inspection_ca"
    assert diagnose("all quiet", [])["cause"] == "inconclusive"
    assert diagnose("", [])["cause"] == "empty"


def test_adoption_calls():
    assert assess(CUSTOMERS["larch"]["metrics"])["status"] == "healthy"
    t = assess(CUSTOMERS["tern"]["metrics"])
    assert t["cause"] == "bypassing_gateway" and t["evidence_weeks"][0] == 4
    assert assess(CUSTOMERS["quill"]["metrics"])["cause"] == "approval_bottleneck"


def test_patterns_need_two_customers():
    m = mine()
    seen = {p["tag"]: p["seen_in"] for p in m["patterns"]}
    assert set(seen["tls_inspect"]) == {"larch", "tern"} and all(len(v) >= 2 for v in seen.values())
    assert all(len(e["seen_in"]) == 1 for e in m["emerging"])


def test_extraction_basics():
    assert tags("Sign-in is Okta over SAML.") == {"idp"}
    assert tags("Lunch is at noon.") == set()
