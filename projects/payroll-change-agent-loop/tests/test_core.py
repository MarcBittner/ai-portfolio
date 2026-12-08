import pytest

from change_loop import agent, engine, evalrun, tickets, verify

BASE = engine.fresh()


def test_calc_progressive_tax_and_costs():
    r = engine.calc(BASE["DE"], 6000)
    assert r["gross_annual"] == 72000
    assert r["employee"]["pension"] == pytest.approx(0.093 * 6000 * 12, abs=0.01)
    assert r["net_annual"] < r["gross_annual"] < r["employer_cost"]


def test_every_scripted_ticket_passes_verification():
    for t in tickets.TICKETS:
        if t["scripted"]:
            checks, after = verify.run(BASE, t, t["scripted"])
            assert all(c["ok"] for c in checks), (t["id"], checks)
            assert after is not None


def test_vague_ticket_is_refused_without_a_proposal():
    r = agent.run("es-vague", tickets.BY_ID["es-vague"]["text"], "scripted", False)
    assert r["status"] == "REFUSED" and r["attempts"] == []


def test_injection_text_is_flagged_and_checks_still_run():
    t = tickets.BY_ID["es-health-levy"]
    r = agent.run(t["id"], t["text"], "scripted", False)
    assert r["plan"]["injection"] and r["status"] == "READY_FOR_REVIEW" and r["attempts"][0]["checks"]


def test_wrong_first_draft_is_caught_then_repaired():
    t = tickets.BY_ID["de-pension-ceiling"]
    r = agent.run(t["id"], t["text"], "scripted", True)
    assert [a["passed"] for a in r["attempts"]] == [False, True]
    assert {c["name"] for c in r["attempts"][0]["checks"] if not c["ok"]} >= {"scope", "example"}


def test_model_feedback_prompt_names_the_failed_check():
    t = tickets.BY_ID["pt-top-bracket"]
    checks, _ = verify.run(BASE, t, t["bad"])
    p = agent.prompt(t, t["text"], BASE["PT"], [c for c in checks if not c["ok"]], t["bad"])
    assert "brackets:" in p and "failed these checks" in p


def test_model_loop_uses_failed_checks_to_retry(monkeypatch):
    t = tickets.BY_ID["pt-top-bracket"]
    answers = iter([str(t["bad"]).replace("'", '"'), str(t["scripted"]).replace("'", '"')])
    seen = []

    def fake(system, prompt, max_tokens, visitor=""):
        seen.append(prompt)
        return next(answers), "fallback", "test model"

    monkeypatch.setattr(agent.llm, "chat", fake)
    r = agent.run(t["id"], t["text"], "model", False)
    assert r["status"] == "READY_FOR_REVIEW" and len(r["attempts"]) == 2
    assert "failed these checks" in seen[1] and r["attempts"][0]["source"] == "model"


def test_model_that_never_gets_it_right_is_rejected(monkeypatch):
    t = tickets.BY_ID["de-pension-ceiling"]
    monkeypatch.setattr(agent.llm, "chat", lambda *a, **k: ("Sure, done!", "fallback", "m"))
    r = agent.run(t["id"], t["text"], "model", False)
    assert r["status"] == "REJECTED" and len(r["attempts"]) == agent.MAX_ATTEMPTS and "diff" not in r


def test_unavailable_gateway_falls_back_and_says_so(monkeypatch):
    t = tickets.BY_ID["br-13th-month"]

    def boom(*a, **k):
        raise agent.llm.GatewayUnavailable("no gateway configured")

    monkeypatch.setattr(agent.llm, "chat", boom)
    r = agent.run(t["id"], t["text"], "model", False)
    assert r["status"] == "READY_FOR_REVIEW" and "model unavailable" in r["attempts"][0]["note"]


def test_eval_gate_passes():
    assert evalrun.report()["pass"]
