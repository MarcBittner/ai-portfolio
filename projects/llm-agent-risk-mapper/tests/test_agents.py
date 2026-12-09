import pytest

from riskmap import agents
from riskmap.coverage import AGENT_RULES
from riskmap.scenarios import SCENARIOS


def rules(sid):
    return [f["rule"] for f in agents.review(SCENARIOS[sid].text)["findings"]]


def test_support_agent_raises_every_class_of_problem():
    r = rules("support-triage")
    assert {"AGT01", "AGT02", "AGT03", "AGT04", "AGT05", "AGT07", "AGT08"} <= set(r)
    assert "AGT06" not in r


def test_untrusted_content_plus_sensitive_data_plus_egress_is_critical():
    f = next(x for x in agents.review(SCENARIOS["support-triage"].text)["findings"] if x["rule"] == "AGT04")
    assert f["severity"] == "critical" and f["decision"] == "fix before launch"
    assert "LLM01" in f["owasp"] and "AML.T0051.001" in f["atlas"]


def test_without_untrusted_content_the_same_path_is_only_high():
    text = """name: a
audit_log: true
limits: {max_tool_calls: 5, budget_usd: 1}
tools:
  - {name: db, reads: [customer_pii], scopes: ["db:read"]}
  - {name: out, network: external, scopes: ["net:post"]}
"""
    f = agents.review(text)["findings"]
    assert [(x["rule"], x["severity"]) for x in f] == [("AGT04", "high")]


def test_control_has_no_findings():
    r = agents.review(SCENARIOS["ticket-summarizer"].text)
    assert r["findings"] == [] and r["score"] == 0


def test_exec_without_sandbox_is_critical_and_sandbox_clears_it():
    r = agents.review(SCENARIOS["research-assistant"].text)
    f = next(x for x in r["findings"] if x["rule"] == "AGT06")
    assert f["severity"] == "critical" and f["verified"]
    assert "sandbox: true" in r["hardened"]


@pytest.mark.parametrize("sid", list(SCENARIOS))
def test_proposed_fixes_leave_nothing_and_each_is_verified(sid):
    r = agents.review(SCENARIOS[sid].text)
    assert r["residual"] == [] and r["score_after"] == 0
    assert all(f["verified"] for f in r["findings"])


def test_wildcard_scope_is_narrowed_by_whether_the_tool_writes():
    r = agents.review(SCENARIOS["support-triage"].text)
    assert "crm:read" in r["hardened"] and "payments:write" in r["hardened"]
    assert "crm:*" not in r["hardened"]


def test_every_finding_mapping_is_inside_the_rule_table():
    for sid in SCENARIOS:
        for f in agents.review(SCENARIOS[sid].text)["findings"]:
            _t, owasp, atlas = AGENT_RULES[f["rule"]]
            assert set(f["owasp"]) <= set(owasp) and set(f["atlas"]) <= set(atlas)


@pytest.mark.parametrize("bad", ["", "- a", "tools: []", "tools: [{scopes: x}]", "tools: [{name: a}, {name: a}]", "name: x\ntools: [{name: a, scopes: x}]", "{"])
def test_bad_manifests_are_refused(bad):
    with pytest.raises(agents.ManifestError):
        agents.parse(bad)


def test_oversize_manifest_is_refused():
    with pytest.raises(agents.ManifestError):
        agents.parse("a" * (agents.MAX_BYTES + 1))
