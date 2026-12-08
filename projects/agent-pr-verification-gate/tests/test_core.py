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


def test_delivery_has_teams_and_no_people():
    r = delivery.report()
    assert set(r["teams"]) == set(delivery.TEAMS)
    assert r["totals"]["selected_usd"] < r["totals"]["full_usd"]
