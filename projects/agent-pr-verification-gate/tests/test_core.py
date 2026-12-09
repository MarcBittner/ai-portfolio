import json

from pr_gate import delivery, gates, llm, review
from pr_gate.evaluate import run
from pr_gate.samples import get, pr


def test_eval_gate_passes():
    e = run()
    assert e["passes"], [r for r in e["rows"] if not r["ok"]]
    assert e["unsafe_auto_merged"] == 0


def test_selection_runs_only_affected_suites_and_fails_open():
    assert gates.select(get("PR-110")) == []
    assert "mobile-device" not in gates.select(get("PR-101"))
    from pr_gate.samples import f

    assert gates.select(pr("X", "x", "web", "AUTO_MERGE", f("scripts/new.sh", ["echo"]))) == list(gates.SUITES)


def test_spend_cap_downgrades_the_model():
    p = get("PR-105")
    d = gates.decide(p)
    assert gates.route_model(p, d)["tier"] == "large"
    assert gates.route_model(p, d, spent=4.99, cap=5)["tier"] == "small"
    assert gates.route_model(p, d, spent=5, cap=5)["tier"] == "none"


def test_model_suggestion_must_quote_the_cited_line():
    p = get("PR-102")
    reply = {"checks": [{"line": 1, "quote": "CREATE INDEX", "risk": "locks", "test": "rehearse"},
                        {"line": 1, "quote": "DROP TABLE", "risk": "made up", "test": "x"},
                        {"line": 9, "quote": "CREATE INDEX", "risk": "wrong line", "test": "x"}]}
    good, bad = review.validate(p, "```json\n" + json.dumps(reply) + "\n```")
    assert [c["line"] for c in good] == [1]
    assert len(bad) == 2
    assert review.validate(p, "looks fine to me")[1]


def test_unusable_model_reply_falls_back_and_says_so(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("nonsense", "fallback", "small CPU model"))
    p = get("PR-102")
    out = review.review(p, gates.decide(p), "large")
    assert out["source"].startswith("offline rules")
    assert out["checks"][0]["line"] == 1


def test_record_rejects_invented_numbers(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("This saves 9999 hours.", "free", "m"))
    out = delivery.record()
    assert "9999" in out["rejected"]["why"]
    assert "9999" not in out["markdown"]


def test_record_rejects_effect_the_facts_do_not_show(monkeypatch):
    bad = ("Given the high number of pull requests (360) in the simulated month, running all suites would be prohibitively expensive, "
           "leading to the decision to focus on affected suites to reduce costs. However, this prioritization increases the waiting time "
           "for the web team in QA, which is now 9.1 hours on average, highlighting the trade-off between resource allocation and team satisfaction.")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(bad, "fallback", "m"))
    out = delivery.record()
    assert "increases the waiting time" in out["rejected"]["why"]
    assert "increases the waiting time" not in out["markdown"]
    assert "rejected" in out["source"]


def test_claim_check_catches_base_form_verbs():
    assert delivery.check_claims("Running every suite would cost $769 and increase waiting times for all teams.")
    assert delivery.check_claims("More test suites increase the web team's QA wait.")


def test_record_keeps_supported_recommendation(monkeypatch):
    good = "Run the affected suites to cut cost from $769 to $246. Start with the mobile team, which waits longest in QA, to reduce that wait."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(good, "free", "m"))
    assert delivery.record()["rejected"] is None


def test_delivery_has_teams_and_no_people():
    r = delivery.report()
    assert set(r["teams"]) == set(delivery.TEAMS)
    assert r["totals"]["selected_usd"] < r["totals"]["full_usd"]
