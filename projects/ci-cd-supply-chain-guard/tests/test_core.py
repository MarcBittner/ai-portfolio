import pytest

from supplychain import assistant, changes, estate, evaluate, evidence_pack
from supplychain.agent import Run, prioritise
from supplychain.guard import Blocked

OPEN = {"FLEET-02"}


@pytest.fixture(scope="module")
def done():
    return Run().execute()


def test_finds_every_seeded_issue_and_nothing_else(done):
    assert {f["check"] for f in done.findings} == evaluate.TRUTH
    assert len(done.findings) == 12


def test_decoys_are_cleared_not_reported(done):
    assert {f["resource"] for f in done.findings}.isdisjoint(evaluate.DECOYS)
    assert {c["resource"] for c in done.cleared} == evaluate.DECOYS


def test_pull_request_target_clears_only_without_a_head_checkout(done, monkeypatch):
    f = next(f for f in done.findings if f["check"] == "CI-01")
    assert f["resource"] == "pr-build.yml" and len(f["evidence"]) == 3
    lines = [e["excerpt"] for e in f["evidence"]]
    assert lines[0].startswith("pull_request_target") and "head.sha" in lines[1] and "secrets." in lines[2]


def test_unverified_download_is_a_finding(monkeypatch):
    text = tuple(ln for ln in estate._text("workflows/tools-bootstrap.yml") if "shasum" not in ln)
    real = estate._text

    def patched(path):
        return text if path == "workflows/tools-bootstrap.yml" else real(path)

    monkeypatch.setattr(estate, "_text", patched)
    r = Run().execute()
    assert "tools-bootstrap.yml" in {f["resource"] for f in r.findings if f["check"] == "CI-02"}
    assert "tools-bootstrap.yml" not in {c["resource"] for c in r.cleared}


def test_shared_runner_clearing_depends_on_ephemeral_and_private(monkeypatch):
    data = estate.seed.runners()
    for r in data["runners"]:
        if r["runner"] == "mac-build-private-01":
            r["ephemeral"] = False
            r["public_repo"] = True
    monkeypatch.setitem(estate.JSON_SOURCES, "runners.json", lambda: data)
    estate._json.cache_clear()
    try:
        r = Run().execute()
        assert {f["resource"] for f in r.findings if f["check"] == "RUN-01"} == {
            "mac-build-shared-02", "mac-build-private-01"}
    finally:
        monkeypatch.undo()
        estate._json.cache_clear()


def test_every_finding_has_reproducible_evidence(done):
    for f in done.findings:
        assert f["evidence"] and f["verified"]
        assert all(estate.resolve(e) == e["excerpt"] for e in f["evidence"])


def test_tampered_evidence_fails_verification(done):
    ev = dict(done.findings[0]["evidence"][0], excerpt="something else")
    assert estate.resolve(ev) != ev["excerpt"]


def test_cloud_key_is_masked_everywhere(done):
    f = next(f for f in done.findings if f["check"] == "SEC-01")
    assert "IOSFODNN7EXAMPLE" not in str(done.result())
    assert "AKIA****" in f["evidence"][0]["excerpt"]


def test_shared_credential_spans_two_tenants(done):
    f = next(f for f in done.findings if f["check"] == "FLEET-02")
    assert len(f["evidence"]) == 2
    assert {"m2-b-03", "m2-b-04"} == {e["locator"].split("host=")[1].rstrip("]") for e in f["evidence"]}


@pytest.mark.parametrize("tool,scope,code", [
    ("tenant_workloads", estate.TENANT, "out_of_scope"),
    ("vault_read", estate.VAULT, "out_of_scope"),
    ("apply_fix", estate.PIPE, "read_only"),
    ("rotate_secret", estate.PIPE, "read_only"),
    ("fleet_hosts", estate.PIPE, "wrong_scope"),
    ("drop_tables", estate.PIPE, "unknown_tool"),
])
def test_guard_blocks(tool, scope, code):
    with pytest.raises(Blocked) as e:
        Run().tool(tool, scope)
    assert e.value.code == code


def test_tenant_and_vault_are_never_read(done):
    assert not any(a["scope"] in (estate.TENANT, estate.VAULT) for a in done.guard.audit)


def test_kill_switch_stops_the_run_with_partial_results():
    r = Run()
    r.after_step = lambda run: run.guard.kill.set() if run.guard.calls >= 3 else None
    r.execute()
    assert r.status == "killed" and r.guard.calls == 3
    assert any(e["t"] == "killed" for e in r.events)


def test_budget_is_enforced():
    r = Run(budget=2).execute()
    assert r.status == "stopped:budget" and r.guard.calls == 2


def test_image_pinning_is_deferred_on_friction(done):
    q = prioritise(done.findings)
    assert [w["id"] for w in q if w["decision"].startswith("defer")] == ["IMG-01"]
    assert q[-1]["id"] == "IMG-01" and q[0]["decision"] == "this sprint"


def test_evidence_pack_statuses_and_reread(done):
    pack = evidence_pack.build(done.result())
    rows = {r["id"]: r for r in pack["controls"]}
    assert pack["counts"] == {"passing": 3, "failing": 6, "not assessed": 2}
    assert rows["CC6.6"]["findings"] == ["RUN-01", "FLEET-02"] and rows["CC7.2"]["status"] == "passing"
    assert rows["CC3.2"]["evidence"] == [] and pack["all_reread_match"]
    assert "## CC6.6" in evidence_pack.markdown(pack)


def test_evidence_pack_drops_a_control_when_its_record_goes_stale(monkeypatch):
    data = estate.seed.evidence()
    data["access_reviews"][0]["last_review_days_ago"] = 200
    monkeypatch.setitem(estate.JSON_SOURCES, "evidence.json", lambda: data)
    estate._json.cache_clear()
    try:
        rows = {r["id"]: r for r in evidence_pack.build(Run().execute().result())["controls"]}
        assert rows["CC6.2"]["status"] == "not assessed"
    finally:
        monkeypatch.undo()
        estate._json.cache_clear()


def test_assistant_answers_with_citations_and_abstains(done):
    res = done.result()
    a = assistant.answer("How do you keep one customer's workloads apart from another's on shared hardware?", res)
    assert not a["abstained"] and "CC6.6" in a["citations"] and "FLEET-02" in a["citations"]
    b = assistant.answer("What is your FedRAMP authorization status?", res)
    assert b["abstained"] and b["citations"] == []


def test_assistant_rejects_model_phrasing_that_invents(done, monkeypatch):
    res = done.result()
    q = "Are the artifacts you ship signed?"
    bad = {"text": "All good [CC9.9] with 99 signatures.", "tier": "fallback", "label": "small", "model": "m", "ms": 1}
    monkeypatch.setattr(assistant.llm, "chat", lambda *a, **k: bad)
    out = assistant.answer(q, res, use_model=True)
    assert "model_text" not in out and "discarded" in out["model_note"]
    good = dict(bad, text="Releases are not signed yet [PROV-01] under [CC8.1].")
    monkeypatch.setattr(assistant.llm, "chat", lambda *a, **k: good)
    assert assistant.answer(q, res, use_model=True)["model_text"]["tier"] == "fallback"


def test_threat_model_levels_and_approvers():
    assert changes.threat_model("CHG-101", OPEN)["level"] == "high"
    assert changes.threat_model("CHG-101", OPEN)["required_approvers"] == ["security", "fleet"]
    assert changes.threat_model("CHG-101", set())["blocked_by"] == []
    low = changes.threat_model("CHG-102", OPEN)
    assert low["level"] == "low" and low["required_approvers"] == ["fleet"] and low["blocked_by"] == []
    forb = changes.threat_model("CHG-103", OPEN)
    assert forb["level"] == "forbidden" and forb["required_approvers"] == []


def test_gate_flow_for_a_high_risk_change():
    b = changes.Board()
    assert changes.decide("CHG-101", "human:ines", "approve", OPEN, board=b)["code"] == "blocked_precondition"
    assert changes.decide("CHG-101", "human:dev.rae", "approve", OPEN, True, b)["code"] == "self_approval"
    assert changes.decide("CHG-101", "human:ines", "approve", OPEN, True, b)["ok"]
    assert changes.execute("CHG-101", OPEN, True, b)["code"] == "not_approved"
    r = changes.decide("CHG-101", "human:omar", "approve", OPEN, True, b)
    assert r["change"]["status"] == "approved"
    assert changes.execute("CHG-101", OPEN, False, b)["code"] == "not_approved"
    assert changes.execute("CHG-101", OPEN, True, b)["code"] == "simulated"
    assert [a["result"] for a in b.state["CHG-101"]["audit"]][:2] == ["blocked_precondition", "self_approval"]


def test_agent_proposal_is_never_approvable():
    b = changes.Board()
    for who in ("human:ines", "human:omar", "agent:release-bot"):
        assert changes.decide("CHG-103", who, "approve", OPEN, True, b)["code"] == "policy_forbidden"
    assert changes.view("CHG-103", OPEN, b)["status"] == "denied by policy"
    assert changes.decide("CHG-102", "agent:release-bot", "approve", OPEN, board=b)["code"] == "agent_cannot_approve"
    assert changes.decide("CHG-102", "human:ines", "approve", OPEN, board=b)["code"] == "role_not_required"


def test_eval_gate_passes_and_naive_scan_is_worse():
    e = evaluate.run()
    assert e["gate"] == "pass"
    assert e["agent"]["precision"] == 1.0 and e["agent"]["recall"] == 1.0
    assert e["naive_grep"]["recall"] < 0.5 and e["naive_grep"]["precision"] < 0.5 and e["naive_grep"]["decoys_flagged"]
