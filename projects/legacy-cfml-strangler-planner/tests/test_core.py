from datetime import date

import pytest

from strangler import cfml, evaluate, narrate, plan, port, tsql
from strangler.samples import MODULES


def scan(name):
    return cfml.scan(MODULES[name]["source"])


def test_scan_flags_injection_and_binds():
    r = scan("agent_commissions.cfm")
    assert [f["kind"] for f in r["findings"]].count("sql-injection") == 2
    sql, params = port.bind_interpolations(port.primary(MODULES["agent_commissions.cfm"]["source"])["sql"], [])
    assert "#" not in sql and params == ["url.agent", "url.month"]


def test_data_classes():
    assert scan("take_payment.cfm")["classes"] == ["PCI"]
    assert scan("member_profile.cfc")["classes"] == ["PHI", "PII"]
    assert scan("quote_lookup.cfm")["classes"] == []


def test_sensitive_log_found():
    assert any(f["kind"] == "sensitive-in-log" for f in scan("member_profile.cfc")["findings"])


def test_tsql_translation():
    sql, notes = tsql.translate("SELECT TOP 5 ISNULL(a, 0) FROM dbo.t WITH (NOLOCK) WHERE d < GETDATE()")
    assert sql == "SELECT COALESCE(a, 0) FROM t WHERE d < now() LIMIT 5" and len(notes) == 5


def test_pci_scope_reduction_renumbers():
    sql, params, dropped = tsql.reduce_pci_scope(
        "INSERT INTO payments (member_id, card_number, cvv, amount) VALUES ($1, $2, $3, $4)",
        ["m", "c", "v", "a"])
    assert sql == "INSERT INTO payments (member_id, amount, card_token) VALUES ($1, $2, $3)"
    assert params == ["m", "a", "token"] and dropped == ["card_number", "cvv"]


def test_port_payment_has_no_card_fields():
    b = port.build("take_payment.cfm", MODULES["take_payment.cfm"]["source"])
    assert "card_number" not in b["handler"] and "cvv" not in b["handler"] and "RETURNING payment_id" in b["sql"]
    assert b["params"] == ["member_id", "amount", "token"]


def test_port_refuses_stored_proc():
    with pytest.raises(port.Unportable):
        port.build("enroll_member.cfm", MODULES["enroll_member.cfm"]["source"])


def test_check_rejects_unsafe_drafts():
    assert evaluate.evaluate()["passed"]


def test_check_ignores_names_inside_sql_string():
    assert port.check('await pool.query("SELECT a FROM t WHERE state = $1", [req.query.s]);',
                      "SELECT a FROM t WHERE state = $1", ["state"]) == "it never uses the parameter state"


def test_freeze_calendar():
    assert plan.in_freeze(date(2026, 11, 1)) and plan.in_freeze(date(2027, 1, 15))
    assert not plan.in_freeze(date(2026, 10, 31)) and not plan.in_freeze(date(2027, 1, 16))
    assert plan.next_cutover(date(2026, 12, 8)) == date(2027, 1, 18)
    assert plan.next_cutover(date(2027, 3, 5)).weekday() < 4


def test_plan_order_and_capacity():
    p = plan.build()
    assert [w["wave"] for w in p["waves"]] == sorted(w["wave"] for w in p["waves"])
    assert p["waves"][0]["module"] == "quote_lookup.cfm"
    assert p["waves"][-1]["legacy_peak_after"] == 0
    assert p["before"]["status"] == "warn" and plan.build(8)["before"]["status"] == "page"
    assert all(not plan.in_freeze(date.fromisoformat(w["cutover"])) for w in p["waves"])


def test_note_check():
    p = plan.build()
    facts, ids, _ = narrate.note_facts(p)
    assert narrate.check("Peak is 75 percent [W1].", facts, ids, ("W1",)) is None
    assert "ids that do not exist" in narrate.check("Peak is 75 percent [W9].", facts, ids)
    assert "not in the facts" in narrate.check("Peak is 99 percent [W1].", facts, ids)


def test_slip_flag_only_where_freeze_moved_the_date():
    waves = plan.build(start=date(2027, 2, 1))["waves"]
    assert not waves[0]["slipped"] and not waves[1]["slipped"]
    assert plan.build()["waves"][0]["slipped"]
