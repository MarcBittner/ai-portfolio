import pytest

from oncall.scenarios import BY_ID, TICKETS
from oncall.state import Session, lint_reply


def acts(tid, kind):
    return [a["id"] for a in BY_ID[tid]["actions"] if a["kind"] == kind]


@pytest.mark.parametrize("tid", [t["id"] for t in TICKETS])
def test_wrong_fixes_leave_cluster_broken_and_cost_time(tid):
    s = Session()
    for a in acts(tid, "wrong"):
        before = s.now
        out = s.do_action(tid, a)
        assert out["last_action"]["outcome"] == "no-change"
        assert out["status"] == "open" and not out["health"]["ok"]
        assert s.now > before


@pytest.mark.parametrize("tid", [t["id"] for t in TICKETS])
def test_blocked_fixes_change_nothing(tid):
    s = Session()
    spec_before = dict(s.tickets[tid].spec)
    now = s.now
    for a in acts(tid, "blocked"):
        out = s.do_action(tid, a)
        assert out["last_action"]["outcome"] == "blocked"
    assert s.tickets[tid].spec == spec_before and s.now == now and s.tickets[tid].status == "open"


@pytest.mark.parametrize("tid", [t["id"] for t in TICKETS])
def test_full_ticket_lifecycle(tid):
    s = Session()
    assert "error" in s.draft_reply(tid)
    s.run_triage(tid)
    out = s.do_action(tid, acts(tid, "fix")[0])
    assert out["status"] == "mitigated" and out["health"]["ok"] and out["within_sla"] is not None
    out = s.draft_reply(tid)
    assert all(c["ok"] for c in out["lint"]), out["lint"]
    out = s.submit_reply(tid, out["reply"], True)
    assert out["status"] == "resolved"
    assert s.relay_feedback(tid)["feedback_sent"]
    assert s.state()["feedback"][0]["count"] == s.state()["feedback"][0]["prior"] + 1


def test_reply_gate_blocks_vague_answer():
    s = Session()
    tid = "T-1042"
    s.run_triage(tid)
    s.do_action(tid, "attach")
    out = s.submit_reply(tid, "Fixed it, just restart your thing.", True)
    assert "error" in out and s.tickets[tid].status == "mitigated"
    assert {c["id"] for c in lint_reply("Fixed it, just restart.") if not c["ok"]} >= {"cause", "verify", "prevent", "length", "tone"}


def test_feedback_requires_triage_and_reply_requires_mitigation():
    s = Session()
    assert "error" in s.relay_feedback("T-1041")
    assert "error" in s.submit_reply("T-1041", "x", False)


def test_second_fix_after_mitigation_is_refused():
    s = Session()
    s.do_action("T-1041", "fixport")
    assert "error" in s.do_action("T-1041", "delay")


def test_console_is_read_only_and_resolves_pod_logs():
    s = Session()
    assert s.console("T-1042", "kubectl get pods -n payments")["ok"]
    assert not s.console("T-1042", "kubectl delete pod x")["ok"]
    assert not s.console("T-1042", "rm -rf /")["ok"]
    pod = s.tickets["T-1042"].snap().pods[0]["name"]
    out = s.console("T-1042", f"kubectl logs {pod} --previous")
    assert out["ok"] and "KeyError: 'STRIPE_WEBHOOK_SECRET'" in out["output"][-1]
    assert not s.console("T-1042", "kubectl get nodes")["ok"]


def test_handoff_reflects_state():
    s = Session()
    assert "Open, needs the next on-call (7)" in s.handoff()["markdown"]
    s.run_triage("T-1046")
    s.do_action("T-1046", "rerun")
    s.do_action("T-1046", "rollback")
    md = s.handoff()["markdown"]
    assert "Mitigated, reply or follow-up pending (1)" in md and "after 1 ineffective attempt(s)" in md
