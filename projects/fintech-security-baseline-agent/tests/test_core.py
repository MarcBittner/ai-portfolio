import pytest

from baseline import assistant, estate, evaluate
from baseline.agent import Run, prioritise
from baseline.guard import Blocked


@pytest.fixture(scope="module")
def done():
    return Run().execute()


def test_finds_every_seeded_issue_and_nothing_else(done):
    assert {f["check"] for f in done.findings} == evaluate.TRUTH
    assert len(done.findings) == 12


def test_decoys_are_cleared_not_reported(done):
    assert {f["resource"] for f in done.findings}.isdisjoint(evaluate.DECOYS)
    assert {c["resource"] for c in done.cleared} == evaluate.DECOYS


def test_breakglass_clearing_depends_on_the_alert(monkeypatch):
    monkeypatch.setitem(estate.JSON_SOURCES, "logging.json", lambda: {"sources": [], "alerts": []})
    estate._json.cache_clear()
    try:
        r = Run().execute()
        assert "breakglass-admin" in {f["resource"] for f in r.findings if f["check"] == "IAM-01"}
        assert "breakglass-admin" not in {c["resource"] for c in r.cleared}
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


def test_departed_but_suspended_user_is_not_flagged(done):
    f = next(f for f in done.findings if f["check"] == "IDP-02")
    assert "tia.gone" not in " ".join(e["locator"] for e in f["evidence"])
    assert len(f["evidence"]) == 2


def test_secret_value_is_masked_in_evidence(done):
    f = next(f for f in done.findings if f["check"] == "CI-02")
    assert "IOSFODNN7EXAMPLE" not in f["evidence"][0]["excerpt"]


@pytest.mark.parametrize("tool,acct,code", [
    ("tf_resources", estate.LEDGER, "out_of_scope"),
    ("apply_fix", estate.PROD, "read_only"),
    ("disable_user", estate.CORP, "read_only"),
    ("idp_users", estate.PROD, "wrong_account"),
    ("drop_tables", estate.PROD, "unknown_tool"),
])
def test_guard_blocks(tool, acct, code):
    with pytest.raises(Blocked) as e:
        Run().tool(tool, acct)
    assert e.value.code == code


def test_ledger_account_is_never_read(done):
    assert not any(a["account"] == estate.LEDGER for a in done.guard.audit)


def test_kill_switch_stops_the_run_with_partial_results():
    r = Run()
    r.after_step = lambda run: run.guard.kill.set() if run.guard.calls >= 3 else None
    r.execute()
    assert r.status == "killed" and r.guard.calls == 3
    assert any(e["t"] == "killed" for e in r.events)


def test_budget_is_enforced():
    r = Run(budget=2).execute()
    assert r.status == "stopped:budget" and r.guard.calls == 2


def test_friction_deferral_is_the_key_rotation(done):
    q = prioritise(done.findings)
    deferred = [w for w in q if w["decision"].startswith("defer")]
    assert [w["id"] for w in deferred] == ["KEY-01"]
    assert q[-1]["id"] == "KEY-01"
    assert q[0]["decision"] == "this sprint"


def test_hcl_reader_keeps_line_numbers():
    blocks = estate._tf("network.tf")[1]
    bastion = next(b for b in blocks if b["attrs"]["name"] == "bastion-ssh")
    line = bastion["children"][0]["lines"]["cidr_blocks"]
    assert '"0.0.0.0/0"' in estate.tf_line("network.tf", line)


def test_assistant_answers_with_citations_and_abstains(done):
    res = done.result()
    a = assistant.answer("How quickly is access removed after someone leaves?", res)
    assert not a["abstained"] and "CC6.2" in a["citations"] and "IDP-02" in a["citations"]
    b = assistant.answer("What is our FedRAMP authorization status?", res)
    assert b["abstained"] and b["citations"] == []


def test_assistant_rejects_model_phrasing_that_invents(done, monkeypatch):
    res = done.result()
    q = "Which alerts cover unusual money movement?"
    bad = {"text": "All good [CC9.9] with 99 alerts.", "tier": "fallback", "label": "small", "model": "m", "ms": 1}
    monkeypatch.setattr(assistant.llm, "chat", lambda *a, **k: bad)
    out = assistant.answer(q, res, use_model=True)
    assert "model_text" not in out and "discarded" in out["model_note"] and out["source"] == "template"
    good = dict(bad, text="Money-movement alerting is missing [LOG-01] under [CC7.2].")
    monkeypatch.setattr(assistant.llm, "chat", lambda *a, **k: good)
    out = assistant.answer(q, res, use_model=True)
    assert out["model_text"]["tier"] == "fallback" and out["answer"].startswith("CC7.2")


def test_eval_gate_passes_and_naive_scan_is_worse():
    e = evaluate.run()
    assert e["gate"] == "pass"
    assert e["agent"]["precision"] == 1.0 and e["agent"]["recall"] == 1.0
    assert e["naive_grep"]["recall"] < 0.5 and e["naive_grep"]["decoys_flagged"]
