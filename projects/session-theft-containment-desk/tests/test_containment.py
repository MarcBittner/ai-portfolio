import pytest

from containdesk.desk import Desk, Refused
from containdesk.evidence import ACCOUNT, EVENTS, footholds, suspicious_sessions
from containdesk.tenant import Tenant

ALL = ["remove_extension", "reset_password", "remove_factor", "revoke_grant", "revoke_sessions", "delete_rule"]


def ready(faults=None, approve=ALL):
    desk = Desk(Tenant(faults=faults))
    desk.investigate()
    desk.approve(approve, desk.digest())
    return desk


def test_one_session_on_two_machines_fires_and_a_vpn_exit_change_does_not():
    assert [s["session"] for s in suspicious_sessions(EVENTS)] == ["s-7f3a"]


def test_plan_covers_only_what_the_stolen_session_made():
    desk = Desk(Tenant())
    desk.investigate()
    targets = {a["id"]: a["target"] for a in desk.plan()}
    assert sorted(targets) == sorted(ALL)
    assert targets["revoke_grant"] == "grant-mailsync"
    assert targets["remove_factor"] == "factor-phone-2"


def test_nothing_runs_without_approval():
    desk = Desk(Tenant())
    desk.investigate()
    with pytest.raises(Refused):
        desk.run()
    assert desk.tenant.writes == []


def test_approval_of_a_different_plan_is_refused():
    desk = Desk(Tenant())
    desk.investigate()
    with pytest.raises(Refused):
        desk.approve(ALL, "0" * 12)


def test_only_approved_actions_run_and_the_rest_keep_the_incident_open():
    desk = ready(approve=["revoke_sessions"])
    desk.run()
    assert [w[0] for w in desk.tenant.writes] == ["revoke_sessions"]
    desk.check_and_retry()
    with pytest.raises(Refused, match="forwarding rule"):
        desk.close()


def test_a_connector_refuses_a_permit_for_something_else():
    tenant = Tenant()
    with pytest.raises(PermissionError):
        tenant.write("delete_rule", "rule-ext", permit=("revoke_sessions", "s-7f3a"))
    with pytest.raises(PermissionError):
        tenant.write("delete_rule", "rule-ext", permit=None)
    assert tenant.present("delete_rule", "rule-ext")


def test_a_success_reply_is_not_proof_so_close_waits_for_a_read_back():
    desk = ready(faults={})
    desk.run()
    with pytest.raises(Refused):
        desk.close()
    desk.check_and_retry()
    desk.close()
    assert desk.stage == "closed"


def test_timeout_leaves_the_step_unknown_and_close_refused():
    desk = ready()
    assert desk.run() == ["delete_rule"]
    assert desk.status["delete_rule"] == "unknown"
    with pytest.raises(Refused, match="forwarding rule"):
        desk.close()


def test_retry_reads_first_then_resends_only_what_is_still_there():
    desk = ready()
    desk.run()
    assert desk.check_and_retry() == []
    names = [w[0] for w in desk.tenant.writes]
    assert names.count("delete_rule") == 2 and names.count("revoke_grant") == 1
    assert set(desk.status.values()) == {"verified"}
    desk.close()
    assert "confirmed by reading the system" in desk.report


def test_a_lost_reply_after_the_change_applied_is_not_sent_twice():
    desk = ready(faults={"delete_rule": ["applied_no_reply"]})
    desk.run()
    desk.check_and_retry()
    assert [w[0] for w in desk.tenant.writes].count("delete_rule") == 1


def test_a_system_that_stays_down_stays_open():
    desk = ready(faults={"delete_rule": ["lost", "lost"]})
    desk.run()
    assert desk.check_and_retry() == ["delete_rule"]
    with pytest.raises(Refused):
        desk.close()


def test_what_was_left_out_can_be_approved_later_and_done_steps_are_not_resent():
    desk = ready(faults={}, approve=["revoke_sessions"])
    desk.run()
    desk.check_and_retry()
    desk.approve(ALL, desk.digest())
    desk.run()
    assert [w[0] for w in desk.tenant.writes].count("revoke_sessions") == 1
    desk.check_and_retry()
    desk.close()
    assert desk.stage == "closed"


def test_second_approval_does_not_resend_a_step_whose_reply_was_lost():
    desk = ready(faults={"delete_rule": ["applied_no_reply"]}, approve=["delete_rule"])
    desk.run()
    desk.approve(ALL, desk.digest())
    desk.run()
    assert [w[0] for w in desk.tenant.writes].count("delete_rule") == 1
    assert desk.check_and_retry() == []


def test_a_step_that_ran_stays_approved_and_cannot_be_approved_twice():
    desk = ready(faults={}, approve=["delete_rule"])
    desk.run()
    with pytest.raises(Refused, match="already run"):
        desk.approve(["delete_rule"], desk.digest())
    desk.approve(["revoke_sessions"], desk.digest())
    assert desk.approved == ["revoke_sessions", "delete_rule"]


def test_the_exposed_password_is_reset_and_the_extension_goes_before_the_session_ends():
    held = footholds(EVENTS)
    assert ("reset_password", ACCOUNT) in [(h["id"], h["target"]) for h in held]
    order = [h["id"] for h in held]
    assert order.index("remove_extension") < order.index("reset_password") < order.index("revoke_sessions")


def test_a_password_is_not_called_exposed_without_the_extension():
    assert "reset_password" not in [h["id"] for h in footholds([e for e in EVENTS if e["kind"] != "extension"])]


def test_an_accepted_step_that_changed_nothing_stays_open():
    desk = ready(faults={"revoke_grant": ["ignored", "ignored"]})
    assert desk.run() == []
    assert desk.check_and_retry() == ["revoke_grant"]
    with pytest.raises(Refused, match="app token"):
        desk.close()


def test_only_approval_makes_a_permit():
    desk = ready(approve=["revoke_sessions"])
    rule = next(h for h in desk.held if h["id"] == "delete_rule")
    with pytest.raises(PermissionError):
        desk.send(rule)
    assert desk.tenant.present("delete_rule", "rule-ext")


def test_the_audit_trail_has_times_and_refusals_and_an_end():
    desk = ready()
    with pytest.raises(Refused):
        desk.close()
    assert "Refused to close" in desk.audit[-1]["what"]
    assert all(a["at"].endswith("Z") for a in desk.audit)
    desk.run()
    with pytest.raises(Refused, match="full"):
        for _ in range(500):
            desk.check_and_retry()
    assert len(desk.audit) < 400


def test_write_up_takes_its_facts_from_the_events():
    desk = ready(faults={})
    desk.run()
    desk.check_and_retry()
    desk.close()
    for h in desk.held:
        assert h["target"] in desk.report
    for fact in ("Downloaded 38 files from the patient scheduling folder (e8)", "since 09:19"):
        assert fact in desk.report
