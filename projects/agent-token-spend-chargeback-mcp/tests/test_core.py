from tokenledger import data, ledger
from tokenledger.audit import Audit
from tokenledger.service import Denied, Service, contains_pii


def test_forecast_flags_risk_fraud_spike():
    s = Service()
    st = {b["team"]: b for b in s.budget_status(s.principal("tok-agent-readonly"))}
    assert st["risk-fraud"]["state"] in {"at-risk", "over"}
    assert st["payments-core"]["state"] == "ok"
    assert ledger.anomalies(s.rows)[0]["team"] == "risk-fraud"


def test_chargeback_allocates_whole_shared_pool():
    s = Service()
    cb = ledger.chargeback(s.rows, s.teams)
    direct = sum(line["direct"] for line in cb["lines"])
    assert abs(cb["total"] - (direct + cb["shared_pool"])) < 0.05


def test_cost_uses_input_and_output_prices():
    assert data.cost("small-fast", 1_000_000, 1_000_000) == 1.2


def test_pii_filter_catches_luhn_card_not_order_number():
    assert contains_pii("card 4111 1111 1111 1111")
    assert contains_pii("mail me at a@b.com")
    assert not contains_pii("order 1234 5678 9012 3456 backfill")


def test_maker_checker_and_two_approvals_over_limit():
    s = Service()
    lead, fin, proc = (s.principal(t) for t in ("tok-risk-lead", "tok-finance", "tok-procurement"))
    r = s.request_increase(lead, "risk-fraud", 4000, "backfill")
    assert r["needs"] == ["finance", "procurement"]
    before = s.teams["risk-fraud"]["budget"]
    s.approve(fin, r["id"])
    assert s.teams["risk-fraud"]["budget"] == before
    try:
        s.approve(fin, r["id"])
        raise AssertionError("same role twice")
    except Denied as e:
        assert e.control == "role"
    s.approve(proc, r["id"])
    assert s.teams["risk-fraud"]["budget"] == before + 4000


def test_requester_and_agent_cannot_approve():
    s = Service()
    lead = s.principal("tok-risk-lead")
    r = s.request_increase(lead, "risk-fraud", 100, "x")
    fin = s.principal("tok-finance")
    own = s.request_increase(fin, "payments-core", 100, "x")
    try:
        s.approve(fin, own["id"])
        raise AssertionError
    except Denied as e:
        assert e.control == "maker-checker"
    for tok, control in (("tok-risk-lead", "scope"), ("tok-agent-readonly", "scope")):
        try:
            s.approve(s.principal(tok), r["id"])
            raise AssertionError
        except Denied as e:
            assert e.control == control


def test_audit_chain_detects_edit():
    a = Audit()
    for i in range(3):
        a.append("u", "act", "ok", {"i": i})
    assert a.verify()["ok"]
    a.entries[1]["detail"]["i"] = 99
    assert a.verify() == {"ok": False, "broken_at": 2, "entries": 3}
