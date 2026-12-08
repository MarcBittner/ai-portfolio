import json

import pytest

from ictrag import gateway, risk
from ictrag.ask import ask, verify
from ictrag.ingest import corpus

Q = "By what date must commercial operation occur, or the landowner may terminate?"


def fake(reply):
    def llm(system, prompt, visitor="", max_tokens=0):
        assert "Dorothy" not in prompt and "4417829930" not in prompt
        return {"text": reply(prompt) if callable(reply) else reply, "tier": "test", "label": "test"}
    return llm


def source_of(prompt, doc):
    return next(line.split()[0] for line in prompt.splitlines() if f"({doc} page" in line)


def test_supported_answer_is_shown():
    quote = "Lessor may terminate this Lease if the Commercial Operation Date has not occurred by December 31, 2027."
    r = ask(corpus(), Q, llm=fake(lambda p: json.dumps(
        {"found": True, "answer": "Lessor may terminate: December 31, 2027", "source": source_of(p, "lease-amendment-2"), "quote": quote})))
    assert r["status"] == "answered", r["reason"]


@pytest.mark.parametrize("answer,quote,doc,page", [
    ("2.0% per year", "Rent shall increase by 2.0% per year on each anniversary of the Commercial Operation Date.", "ground-lease", 2),
    ("$25 per MW per day", "Seller shall pay delay damages of $250 per MW per day", "ppa", 2),
    ("200 hours", "Curtailment compensation is capped at 200 hours per year.", "ppa", 1),
])
def test_unsupported_answers_are_blocked(answer, quote, doc, page):
    shown = [p for p in corpus() if (p.doc, p.number) == (doc, page)]
    checks = verify(corpus(), "rent delay damages curtailment", {"answer": answer, "quote": quote, "source": "S1"}, shown)
    assert not all(c["ok"] for c in checks)


def test_bare_yes_is_blocked():
    quote = "Lessor may terminate this Lease if the Commercial Operation Date has not occurred by December 31, 2027."
    r = ask(corpus(), Q, llm=fake(lambda p: json.dumps(
        {"found": True, "answer": "false", "source": source_of(p, "lease-amendment-2"), "quote": quote})))
    assert r["status"] == "blocked"


def test_not_found_and_outage_abstain():
    assert ask(corpus(), Q, llm=fake('{"found": false}'))["status"] == "abstain"

    def down(*a, **k):
        raise gateway.GatewayError("down")

    assert ask(corpus(), Q, llm=down)["status"] == "abstain"


def test_risk_model_beats_base_rate_and_scan_changes_the_answer():
    args = ("2027-11-30", "2028-05-31", 250.0, [150, 34, 1, 3.5, 1])
    late = risk.assess("2027-12-15", *args)
    clear = risk.assess("2027-09-01", *args)
    assert late["action"].startswith("escalate") and late["margin_days"] == -15
    assert late["p_miss_guaranteed_cod"] > clear["p_miss_guaranteed_cod"]
    m = late["model_eval"]
    assert m["brier_model"] < m["brier_base_rate"]
