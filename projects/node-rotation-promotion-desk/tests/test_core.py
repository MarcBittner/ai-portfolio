from noderot import engine, evaluate, llm
from noderot.api import facts_for

ALL = engine.known_fixes()
STAGING = [f.id for f in engine.findings(engine.base_cluster("staging"))]


def run(env, fixes=()):
    return engine.rotate(engine.apply_fixes(engine.base_cluster(env), list(fixes)))


def test_eval_cases_match():
    report = evaluate.run()
    assert report["passed"] == report["total"], [r for r in report["rows"] if not r["pass"]]


def test_staging_shows_its_problems_and_the_fixes_clear_them():
    before = run("staging")
    assert before.completed and not before.clean
    assert "report-renderer" in before.outage_seconds
    assert "analysis-worker" in before.error_seconds
    assert run("staging", STAGING).clean


def test_force_drain_is_worse_than_a_planned_rotation():
    cluster = engine.base_cluster("staging")
    assert set(engine.naive(cluster).outage_seconds) == set(cluster.workloads)
    assert len(engine.rotate(cluster).outage_seconds) < len(cluster.workloads)


def test_production_has_problems_staging_cannot_show():
    assert not run("production", STAGING).completed
    assert run("production", ALL).clean


def gate(fixes, digest=None, approver="lead", hand_edit=False):
    digest = engine.change_digest(fixes) if digest is None else digest
    checks, _ = engine.promotion_gate(fixes, digest, "release-bot", approver, hand_edit)
    return {c.name: c.ok for c in checks}


def test_gate_passes_only_when_every_check_does():
    assert all(gate(ALL).values())
    assert not all(gate(STAGING).values())
    assert not all(gate(ALL, digest="").values())
    assert not all(gate(ALL, digest=engine.change_digest(STAGING)).values())
    assert not all(gate(ALL, approver="").values())
    assert not all(gate(ALL, approver="Release-Bot").values())
    assert not all(gate(ALL, hand_edit=True).values())


def test_digest_follows_the_change_not_the_order():
    assert engine.change_digest(ALL) == engine.change_digest(list(reversed(ALL)))
    assert engine.change_digest(ALL) != engine.change_digest(STAGING)


def test_model_reply_with_an_invented_number_is_rejected():
    facts, _ = facts_for("production", [])
    assert not llm.grounded("The rotation takes 987 minutes.", facts)


def test_offline_brief_uses_the_template(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    facts, template = facts_for("staging", [])
    out = llm.explain(facts, template)
    assert out.tier == "offline" and out.text == template


def test_model_reply_that_omits_the_result_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "_gateway", lambda *a: ("Please monitor carefully.", "fallback", "small model"))
    out = llm.explain("facts", "template", must_mention=["no outage"])
    assert out.text == "template" and not out.grounded
