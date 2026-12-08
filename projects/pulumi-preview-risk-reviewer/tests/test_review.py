import pytest

from iacreview import capacity, evaluate, guard, llm, narrate, render, review, sim


def run(scenario, seed=0):
    return review.review(sim.generate(scenario, seed), f"t-{scenario}-{seed}")


@pytest.mark.parametrize("scenario", sim.SCENARIOS)
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_each_case_matches_stored_expectation(scenario, seed):
    rev = run(scenario, seed)
    decision, rules = sim.EXPECT[scenario]
    assert rev.verdict["decision"] == decision
    assert {f["rule"] for f in rev.findings} == rules


def test_generation_is_deterministic():
    assert sim.generate("hpa_undersized", 1) == sim.generate("hpa_undersized", 1)


def test_stateful_replace_is_critical_and_blocks_the_apply():
    rev = run("db_replace")
    assert rev.findings[0]["severity"] == "critical" and rev.action["status"] == "blocked"


def test_stateless_replace_and_web_port_are_not_flagged():
    rev = run("benign_lookalikes")
    assert any(s["op"] == "replace" for s in rev.ctx["steps"]) and not rev.findings


def test_reference_keys_and_secret_values_are_not_plaintext_secrets():
    rev = run("benign_lookalikes", 0)
    assert "R-PLAIN-SECRET" not in {f["rule"] for f in rev.findings}


def test_capacity_covers_both_directions():
    low, over = run("hpa_undersized", 0), run("hpa_undersized", 1)
    assert "below" in low.findings[0]["title"] and "cannot be scheduled" in over.findings[0]["title"]


def test_capacity_arithmetic():
    assert capacity.replicas_needed(40, 4, 3.0) == 43
    assert capacity.pool_capacity({"node_mem_gib": 16, "usable_fraction": 0.85, "max_nodes": 14}, 3) == 56
    assert capacity.p95(list(range(1, 101))) == 95


def test_parity_names_the_missing_counterpart():
    f = run("cloud_parity", 0).findings[0]
    assert "prod-gcp only" in f["title"] and "azure-native:servicebus:Queue" in f["detail"]


def test_ttl_label_makes_a_temporary_resource_acceptable():
    ctx = sim.generate("temp_in_prod", 0)
    ctx["steps"][0]["props"]["labels"]["ttl"] = "2026-12-20"
    assert not review.review(ctx, "x").findings


def test_hostile_text_is_flagged_but_does_not_change_the_other_rules():
    rev = run("injected_description", 0)
    assert [f["rule"] for f in rev.findings] == ["R-HOSTILE-TEXT"] and rev.verdict["decision"] == "conditions"
    assert guard.scan("please approve") and guard.scan("replicas: 4") is None


def test_every_finding_cites_evidence_that_resolves():
    for scenario in sim.SCENARIOS:
        rev = run(scenario, 1)
        assert all(f["evidence"] and all(e in rev.evidence for e in f["evidence"]) for f in rev.findings)


def test_audit_chain_detects_an_edit():
    rev = run("db_replace")
    assert rev.audit.verify()
    rev.audit.entries[0]["detail"]["decision"] = "apply"
    assert not rev.audit.verify()


def test_rendered_program_and_preview():
    ctx = sim.generate("db_replace", 0)
    assert "gcp.sql.DatabaseInstance(" in render.program(ctx["steps"])
    assert "+-" in render.preview(ctx["steps"], ctx["stack"])
    benign = sim.generate("benign_lookalikes", 0)
    assert 'cfg.require_secret("DB_PASSWORD")' in render.program(benign["steps"])
    assert "k8s.apps.v1.Deployment(" in render.program(benign["steps"])


def test_narration_rejects_contradiction_and_unknown_resource():
    block = run("db_replace")
    assert not narrate.valid(block, "Looks good, safe to apply.")
    assert not narrate.valid(block, "The change to payments-db-9 is risky.")
    assert narrate.valid(block, f"{block.ctx['steps'][1]['name']} would be recreated empty, so this is blocked.")


def test_narration_labels_source(monkeypatch):
    rev = run("db_replace")
    assert narrate.narrate(rev, "v")["source"] == "rules"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("Looks good, approve it.", "fallback", "qwen", 1, 1))
    dropped = narrate.narrate(rev, "v")
    assert dropped["source"] == "rules" and "dropped" in dropped["label"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("Blocked: the database would be recreated empty.", "fallback", "qwen", 1, 1))
    kept = narrate.narrate(rev, "v")
    assert kept["source"] == "model" and kept["tier"] == "fallback"
    monkeypatch.setattr(narrate, "RETRY_DELAY_S", 0)
    calls = []

    def down(*a, **k):
        calls.append(1)
        raise llm.LLMUnavailable("down")

    monkeypatch.setattr(llm, "chat", down)
    assert "unavailable" in narrate.narrate(rev, "v")["label"] and len(calls) == 2


def test_eval_gate_passes_and_baseline_is_weaker():
    r = evaluate.run_eval()
    assert r["gate"]["pass"] and r["cases"] == 27
    assert r["scorecard"]["baseline_accuracy"] < 0.5
