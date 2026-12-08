from fastapi.testclient import TestClient

from variance import agent, api, evals, extract
from variance.data import generate, true_variance


def dead(*_, **__):
    return {"ok": False, "text": "", "tier": "none", "label": "no model"}


def says(text):
    return lambda *_, **__: {"ok": True, "text": text, "tier": "fallback", "label": "small model"}


def test_full_rules_never_claim_money_that_is_not_owed():
    for seed in range(5):
        w = generate(seed)
        for line in w.lines:
            got = agent.assess(w, line)["variance"]
            assert not got or abs(got - true_variance(w.terms[line.code], line)) < 1


def test_unreadable_clause_means_abstain_not_guess():
    w = generate(0, hard_share=1.0)
    amended = [x for x in w.lines if w.terms[x.code].amend]
    assert all(agent.assess(w, x)["status"] == "needs_reading" for x in amended)


def test_grounding_rejects_values_not_in_the_clause():
    text = "from the first day of June 2026 onward the rate is $13,950."
    assert extract.grounded("amend", text, '{"rate": 13950, "effective": "2026-06-01"}')[0]
    assert extract.grounded("amend", text, '{"rate": 14000, "effective": "2026-06-01"}')[0] is None
    assert extract.grounded("amend", text, '{"rate": 13950, "effective": "2026-07-01"}')[0] is None
    assert extract.grounded("amend", text, "the rate is 13950")[0] is None


def test_rejected_reading_is_retried_with_the_reason():
    w = generate(0, hard_share=1.0)
    clause = next(c for c in w.clauses if c.kind == "exception")
    rate = w.terms[clause.code].exception
    prompts = []

    def chat(_system, ask, **_):
        prompts.append(ask)
        return says('{"rate": 1}' if len(prompts) == 1 else f'{{"rate": {rate}}}')()

    got, _, attempts = agent.read_with_model(clause, chat)
    assert got == {"rate": rate} and "rejected" in prompts[1]
    assert [a["accepted"] for a in attempts] == [False, True]


def test_memo_with_invented_amount_is_replaced():
    w = generate(7)
    line = next(x for x in w.lines if agent.assess(w, x)["status"] == "opportunity")
    r = agent.assess(w, line)
    m = agent.memo(line, "item", r, says("You lost $999,999. Call them."))
    assert m["by"] == "template" and "invented" in m["note"]
    assert agent.memo(line, "item", r, dead)["by"] == "template"


def test_gate_passes_and_can_fail():
    report = evals.experiment(12)
    assert evals.gate(report) == []
    report["arms"][2]["areas"]["pharmacy"] = {**report["arms"][2]["areas"]["pharmacy"], "precision": 0.5}
    report = {**report}
    assert evals.gate(report)
    evals.experiment.cache_clear()


def test_guided_path_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(api.app)
    assert c.get("/health").status_code == 200
    assert "Contract variance agent" in c.get("/").text
    rows = c.get("/api/queue").json()["rows"]
    assert {r["status"] for r in rows} == {"opportunity", "needs_reading", "clear"}
    out = c.post("/api/investigate", json={"line": rows[0]["id"]}).json()
    assert out["result"]["status"] == "opportunity" and out["memo"]["by"] == "template"
    assert c.post("/api/decide", json={"line": rows[0]["id"], "approve": True}).status_code == 200
    clear = next(r for r in rows if r["status"] == "clear")
    assert c.post("/api/decide", json={"line": clear["id"], "approve": True}).status_code == 409
