import pytest

from policy_gate import identity
from policy_gate.engine import evaluate
from policy_gate.ledger import Ledger
from policy_gate.policy import Policy, diff, lint, seed_policy
from policy_gate.sessions import Session, make_intent

TS = "2026-12-08T10:00:00Z"


def _submit(lg, agent, cp, dollars, tamper=False):
    i = make_intent(agent, cp, round(dollars * 100), "t", lg.clock())
    sig = identity.sign(i)
    if tamper:
        i["amount_cents"] += 1
    return lg.submit(i, sig)


def test_signature_roundtrip_and_tamper():
    i = make_intent("procure-01", "northwind-freight", 100, "m", TS)
    sig = identity.sign(i)
    assert identity.verify(i, sig)
    assert not identity.verify(i | {"amount_cents": 101}, sig)
    assert not identity.verify(i | {"agent_id": "legal-02"}, sig)
    assert not identity.verify({"agent_id": "nobody"}, sig)


def test_every_rule_is_recorded_even_after_a_deny():
    i = make_intent("procure-01", "orchid-holdings", 31000, "x", TS)
    ev = evaluate(i, True, seed_policy(), 0)
    assert ev["verdict"] == "deny" and len(ev["rules"]) == 10
    assert {r["rule"] for r in ev["rules"] if r["result"] == "deny"} == {"scope", "counterparty", "region"}


def test_untrusted_intent_skips_all_other_rules():
    i = make_intent("procure-01", "northwind-freight", 100, "x", TS)
    ev = evaluate(i, False, seed_policy(), 0)
    assert ev["reason"] == "identity" and all(r["result"] == "skipped" for r in ev["rules"][1:])


def test_deny_never_reaches_execution(monkeypatch):
    lg = Ledger()
    calls = []
    monkeypatch.setattr(lg, "_execute", lambda c: calls.append(c) or "ref")
    _submit(lg, "procure-01", "orchid-holdings", 100)
    _submit(lg, "procure-01", "cobalt-cloud", 6000)
    _submit(lg, "procure-01", "northwind-freight", 100, tamper=True)
    _submit(lg, "legal-02", "lumen-legal", 3100)
    assert calls == []
    _submit(lg, "procure-01", "northwind-freight", 100)
    assert calls == [10000]


def test_daily_cap_counts_allowed_and_held_only():
    lg = Ledger()
    _submit(lg, "procure-01", "cobalt-cloud", 6000)
    assert lg.spent_today("procure-01", lg.clock()[:10]) == 0
    _submit(lg, "procure-01", "cobalt-cloud", 2400)
    _submit(lg, "procure-01", "cobalt-cloud", 2400)
    _submit(lg, "procure-01", "cobalt-cloud", 2400)
    e = _submit(lg, "procure-01", "cobalt-cloud", 2400)
    assert e["evaluation"]["verdict"] == "deny" and e["evaluation"]["reason"] == "daily_cap"


def test_hold_approve_and_reject():
    lg = Ledger()
    a = _submit(lg, "legal-02", "lumen-legal", 3100)
    b = _submit(lg, "legal-02", "lumen-legal", 3200)
    before = lg.balance
    lg.decide(a["seq"], True)
    lg.decide(b["seq"], False)
    assert lg.status_of(a["seq"])["status"] == "executed" and lg.status_of(b["seq"])["status"] == "rejected"
    assert lg.balance == before - 310000
    with pytest.raises(ValueError):
        lg.decide(a["seq"], True)


def test_replay_reproduces_and_detects_policy_versions():
    s = Session()
    lg = s.ledger
    _submit(lg, "procure-01", "northwind-freight", 1200)
    lg.activate(lg.active.model_copy(update={"max_per_tx": 1000}))
    _submit(lg, "procure-01", "northwind-freight", 1200)
    r = lg.replay()
    assert r["changed"] == 0 and lg.entries[-1]["evaluation"]["verdict"] == "deny" and lg.entries[-1]["policy_version"] == 2


def test_what_if_shows_changed_verdicts():
    lg = Session().ledger
    tight = lg.active.model_copy(update={"max_per_tx": 1000})
    r = lg.replay(tight)
    assert r["mode"] == "what-if" and r["changed"] > 0
    assert all(row["replayed"] == "deny" for row in r["rows"] if row["changed"])


def test_chain_detects_tamper():
    lg = Session().ledger
    assert lg.verify_chain()["ok"]
    lg.tamper(2)
    c = lg.verify_chain()
    assert not c["ok"] and c["broken_at"] == 2


def test_seed_matches_story():
    lg = Session().ledger
    assert lg.spent_today("procure-01", lg.clock()[:10]) == 527000
    assert [e["evaluation"]["verdict"] for e in lg.entries] == ["allow", "allow", "allow", "allow", "hold", "deny", "deny"]


def test_policy_validation_and_lint():
    with pytest.raises(ValueError):
        Policy(max_per_tx=10, daily_cap=10, allowed_counterparties=["nobody"])
    with pytest.raises(ValueError):
        Policy(max_per_tx=2_000_000, daily_cap=10)
    p = seed_policy().model_copy(update={"approval_over": 9000, "allowed_counterparties": []})
    levels = {x["level"] for x in lint(p)}
    assert levels == {"warn", "error"}
    assert diff(seed_policy(), p)[0]["field"] in {"approval_over", "allowed_counterparties"}
