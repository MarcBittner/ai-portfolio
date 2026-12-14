import pytest

from gkdesk import warehouse
from gkdesk.agent import Desk
from gkdesk.runtime import Denied


@pytest.fixture
def desk():
    return Desk()


def test_answer_cites_permitted_source(desk):
    it = desk.run_ticket("T1")
    assert it["status"] == "pending_approval"
    assert "14 days" in it["draft"] and {c["doc"] for c in it["citations"]} == {"D2"}


def test_overdue_source_is_flagged(desk):
    it = desk.run_ticket("T2")
    assert any("past its review date" in f for f in it["flags"])


def test_conflict_is_withheld_and_routed_to_owner(desk):
    it = desk.run_ticket("T3")
    assert it["status"] == "withheld" and "retention = 3 vs 5" in it["reason"]
    assert it["action"]["tool"] == "jira.create_task"


def test_restricted_source_never_reaches_customer(desk):
    it = desk.run_ticket("T4")
    assert it["status"] == "withheld" and it["citations"] == []
    assert "Security approvers" not in str(it)


def test_write_needs_approval_and_is_audited(desk):
    it = desk.run_ticket("T1")
    assert "needs a person's approval" in desk.try_unapproved_write(it["id"])
    assert desk.conn.effects == []
    desk.approve(it["id"], "Support lead")
    assert desk.conn.effects[0]["tool"] == "zendesk.reply"
    with pytest.raises(Denied):
        desk.approve(it["id"], "Support lead")
    assert desk.audit.verify()["intact"] is True


def test_role_without_grant_is_refused(desk):
    assert "no grant" in desk.try_foreign_tool("customer", "netsuite.hold_invoice")
    assert "not in the approved" in desk.try_foreign_tool("finance", "gmail.send")


def test_ap_and_renewal_workflows(desk):
    ap = desk.run_ticket("T5")
    assert "no purchase order" in ap["draft"] and "2 approvals" in ap["draft"]
    rn = desk.run_ticket("T6")
    assert "2026-12-15" in rn["draft"]


def test_sql_guard():
    assert warehouse.run("SELECT month, issued FROM v_certificates_monthly WHERE month='2026-11'")["rows"] == [["2026-11", 502600]]
    for bad in ("DROP TABLE raw_certificates", "SELECT account_email FROM raw_certificates", "SELECT 1; DELETE FROM x"):
        with pytest.raises(warehouse.Refused):
            warehouse.run(bad)


def test_database_itself_is_read_only():
    con = warehouse.readonly()
    with pytest.raises(Exception, match="readonly"):
        con.execute("DELETE FROM raw_certificates")


def test_metric_routing(desk):
    assert desk.metric("How many certificates were issued in November?", "support")["result"]["rows"][0][1] == 502600
    assert desk.metric("what is our churn", "support")["status"] == "no_metric"


def test_change_flags_outdated_draft_and_redraft(desk):
    t1, t3 = desk.run_ticket("T1"), desk.run_ticket("T3")
    out = desk.change("export_expiry")
    assert [c["id"] for c in out["changed"]] == [t1["id"]]
    assert "30 days" in desk.redraft(t1["id"])["draft"]
    out = desk.change("help_centre_fix")
    assert any(c["id"] == t3["id"] for c in out["changed"])
    assert not any(c["fact"] == "retention" for c in out["conflicts_now"])
    assert desk.redraft(t3["id"])["status"] == "pending_approval"


def test_eval_gate_and_guards(desk):
    ok = desk.evaluate({"permissions": True, "conflicts": True})
    assert ok["gate_pass"] and ok["leaks"] == 0 and ok["accuracy"] == 1.0
    leaky = desk.evaluate({"permissions": False, "conflicts": True})
    assert not leaky["gate_pass"] and leaky["leaks"] > 0
    assert not desk.evaluate({"permissions": True, "conflicts": False})["gate_pass"]


def test_audit_tamper_detected(desk):
    desk.run_ticket("T1")
    desk.audit.entries[1]["ok"] = False
    assert desk.audit.verify()["intact"] is False
