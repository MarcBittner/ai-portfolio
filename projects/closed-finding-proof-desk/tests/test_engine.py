"""Cases worked out by hand. Policy unless stated: critical 15 days, high 30, KEV 14."""
import random
from datetime import date, timedelta
from itertools import pairwise

import pytest

from closureproof.engine import Policy, evaluate
from closureproof.parse import HEADERS, DataError, load


def files(tickets=(), scans=(), assets=("a1,Payments,yes,",), exceptions=(), retests=()):
    rows = {"tickets": tickets, "scans": scans, "assets": assets, "exceptions": exceptions, "retests": retests}
    return {name: "\n".join([",".join(HEADERS[name]), *lines]) for name, lines in rows.items()}


def ticket(tid="T1", asset="a1", vuln="V1", sev="critical", src="critical", check="auth", opened="2026-11-01",
           status="closed", closed="2026-11-10", reason="fixed", kev=""):
    if status != "closed":
        closed, reason = "", ""
    return f"{tid},{asset},{vuln},Flaw,{sev},{src},{check},{opened},{status},{closed},{reason},{kev}"


def run(as_of="2026-11-30", scope="critical_kev", policy=None, **parts):
    return evaluate(load(files(**parts)), date.fromisoformat(as_of), policy or Policy(), scope)


def only(result):
    assert len(result["findings"]) == 1
    return result["findings"][0]


def test_a_scan_that_could_not_log_in_proves_nothing():
    f = only(run(tickets=[ticket()], scans=["2026-11-01,a1,yes,V1", "2026-11-12,a1,failed,"]))
    assert (f["verdict"], f["outcome"], f["cause"]) == ("no_proof", "unproven", "login_failed")


def test_a_clean_authenticated_scan_proves_the_fix_on_the_closure_date():
    f = only(run(tickets=[ticket()], scans=["2026-11-01,a1,yes,V1", "2026-11-12,a1,yes,"]))
    assert (f["verdict"], f["outcome"], f["due"]) == ("proven", "on_time", "2026-11-16")


def test_no_scan_since_closure():
    f = only(run(tickets=[ticket()], scans=["2026-11-01,a1,yes,V1"]))
    assert (f["verdict"], f["cause"]) == ("no_proof", "not_scanned")


def test_seen_after_closure_is_still_there_and_the_clock_never_stopped():
    f = only(run(tickets=[ticket()], scans=["2026-11-01,a1,yes,V1", "2026-11-20,a1,yes,V1"]))
    assert (f["verdict"], f["outcome"], f["days_over"]) == ("still_there", "overdue", 14)


def test_found_again_then_clean_counts_the_later_date_not_the_ticket_date():
    f = only(run(tickets=[ticket()], scans=["2026-11-20,a1,yes,V1", "2026-11-25,a1,yes,"]))
    assert (f["verdict"], f["outcome"]) == ("proven", "late")


def test_a_remote_check_needs_no_login():
    f = only(run(tickets=[ticket(check="remote")], scans=["2026-11-12,a1,none,"]))
    assert f["verdict"] == "proven"


@pytest.mark.parametrize("retests,verdict", [
    ([], "no_proof"), (["T1,2026-11-12,pass"], "proven"), (["T1,2026-11-12,fail"], "still_there"),
    (["T1,2026-11-05,pass"], "proven"), (["T1,2026-10-20,pass"], "no_proof"),
])
def test_a_bounty_or_pentest_finding_needs_a_retest_on_the_current_ticket(retests, verdict):
    f = only(run(tickets=[ticket(check="manual")], scans=["2026-11-12,a1,yes,"], retests=retests))
    assert f["verdict"] == verdict


@pytest.mark.parametrize("retired,scans,verdict", [
    ("", [], "no_proof"),
    ("2026-11-10", [], "proven"),
    ("2026-11-10", ["2026-11-20,a1,none,"], "still_there"),
    ("", ["2026-11-20,a1,yes,V1"], "still_there"),
])
def test_retired_host(retired, scans, verdict):
    f = only(run(tickets=[ticket(reason="retired")], scans=scans, assets=[f"a1,Payments,yes,{retired}"]))
    assert f["verdict"] == verdict


def test_raising_a_new_ticket_does_not_restart_the_clock():
    r = run(tickets=[ticket("T1", opened="2026-10-01", closed="2026-10-10"),
                     ticket("T2", opened="2026-11-20", closed="2026-11-25")],
            scans=["2026-10-01,a1,yes,V1", "2026-10-12,a1,yes,", "2026-11-20,a1,yes,V1", "2026-11-27,a1,yes,"])
    f = only(r)
    assert (f["first_seen"], f["due"], f["outcome"]) == ("2026-10-01", "2026-10-16", "late")
    assert (r["reported"]["met"], r["reported"]["total"]) == (2, 2)
    assert (r["proven"]["met"], r["proven"]["total"]) == (0, 1)


def test_a_lowered_severity_keeps_the_scanner_deadline():
    r = run(tickets=[ticket(sev="high", closed="2026-11-25")], scans=["2026-11-27,a1,yes,"])
    f = only(r)
    assert (f["severity"], f["due"], f["outcome"]) == ("critical", "2026-11-16", "late")
    assert r["reported"]["total"] == 0 and r["proven"]["total"] == 1


def test_kev_deadline_runs_from_the_listing_when_that_is_later():
    f = only(run(tickets=[ticket(sev="high", src="high", kev="2026-11-03", status="open")]))
    assert f["due"] == "2026-11-17"


@pytest.mark.parametrize("exception,kev,problem", [
    ("T1,vp,2026-11-01,2026-12-31,segmented", "", None),
    ("T1,director,2026-11-01,2026-12-31,segmented", "", "approver"),
    ("T1,vp,2026-11-01,2026-12-31,segmented", "2026-11-02", "approver"),
    ("T1,ciso,2026-11-01,2026-12-31,", "", "control"),
    ("T1,ciso,2026-08-01,2026-10-01,segmented", "", "expired"),
    ("T1,ciso,2026-11-01,2027-06-01,segmented", "", "too_long"),
    (None, "", "missing"),
])
def test_an_exception_counts_only_while_it_holds(exception, kev, problem):
    r = run(tickets=[ticket(status="accepted", kev=kev)], exceptions=[exception] if exception else [])
    f = only(r)
    assert f["verdict"] == ("accepted" if problem is None else "bad_exception")
    assert f["cause"] == problem
    assert r["proven"]["total"] == (0 if problem is None else 1)


def test_false_positive_needs_a_second_check():
    assert only(run(tickets=[ticket(reason="false_positive")]))["verdict"] == "no_proof"
    r = run(tickets=[ticket(reason="false_positive")], retests=["T1,2026-11-12,pass"])
    assert only(r)["verdict"] == "false_positive" and r["proven"]["total"] == 0


def test_an_open_finding_is_not_counted_before_its_date():
    r = run(as_of="2026-11-05", tickets=[ticket(status="open")])
    assert only(r)["outcome"] == "not_due" and r["proven"]["pct"] is None


def test_as_of_hides_what_had_not_happened_yet():
    f = only(run(as_of="2026-11-05", tickets=[ticket()], scans=["2026-11-12,a1,yes,"]))
    assert f["verdict"] == "open"


def test_policy_days_change_the_verdict():
    parts = {"tickets": [ticket()], "scans": ["2026-11-12,a1,yes,"]}
    assert only(run(**parts))["outcome"] == "on_time"
    assert only(run(policy=Policy(critical=7), **parts))["outcome"] == "late"


def test_bad_rows_are_named_by_file_and_line():
    with pytest.raises(DataError) as e:
        load(files(tickets=[ticket("T0", opened="11/01/2026"), ticket("T1"), ticket("T1")], scans=["2026-11-12,a1,maybe,"]))
    text = " | ".join(e.value.problems)
    assert "tickets line 2" in text and "tickets line 4" in text and "scans line 2" in text


def test_missing_column_and_empty_tickets_are_refused():
    broken = files(tickets=[ticket()]) | {"scans": "date,asset,found"}
    with pytest.raises(DataError, match="login"):
        load(broken)
    with pytest.raises(DataError, match="scans: empty"):
        load(files(tickets=[ticket()]) | {"scans": " "})
    with pytest.raises(DataError, match="no rows"):
        load(files())


def test_a_clean_scan_between_the_last_detection_and_the_closure_is_proof():
    f = only(run(tickets=[ticket()], scans=["2026-11-01,a1,yes,V1", "2026-11-08,a1,yes,"]))
    assert (f["verdict"], f["outcome"]) == ("proven", "on_time")


def test_a_scan_before_closure_proves_nothing_if_no_scan_ever_saw_the_flaw():
    f = only(run(tickets=[ticket()], scans=["2026-11-08,a1,yes,"]))
    assert f["verdict"] == "no_proof"


def test_a_false_positive_leaves_the_tracker_figure_and_returns_if_unconfirmed():
    r = run(tickets=[ticket(reason="false_positive")])
    assert r["reported"]["total"] == 0 and (r["proven"]["met"], r["proven"]["total"]) == (0, 1)
    assert r["steps"][-1]["tickets"] == ["T1"]


def test_a_kev_listing_after_the_report_date_is_not_known_yet():
    r = run(as_of="2026-11-05", tickets=[ticket(sev="high", src="high", status="open", kev="2026-11-20")])
    assert r["findings"] == []


def test_a_host_retired_after_the_ticket_was_closed_counts_from_the_retirement():
    r = run(tickets=[ticket(reason="retired")], scans=["2026-11-15,a1,yes,V1"], assets=["a1,Payments,yes,2026-11-20"])
    f = only(r)
    assert (f["verdict"], f["outcome"], f["days_over"]) == ("proven", "late", 4)


def test_a_retest_failed_before_the_closure_is_missing_proof_not_a_reappearance():
    f = only(run(tickets=[ticket(check="manual")], retests=["T1,2026-11-05,fail"]))
    assert (f["verdict"], f["cause"]) == ("no_proof", "no_retest")
    assert "Nobody has retested" not in f["why"]


@pytest.mark.parametrize("check,scans,retests", [
    ("auth", ["2026-11-08,a1,yes,V1"], ["T1,2026-11-05,pass"]),
    ("manual", [], ["T1,2026-11-03,pass", "T1,2026-11-06,fail"]),
])
def test_a_pass_that_is_older_than_the_last_sighting_proves_nothing(check, scans, retests):
    assert only(run(tickets=[ticket(check=check)], scans=scans, retests=retests))["verdict"] == "no_proof"


@pytest.mark.parametrize("scans,verdict", [([], "no_proof"), (["2026-11-12,a1,yes,V1"], "still_there")])
def test_a_closure_that_does_not_hold_is_left_out_until_its_due_date(scans, verdict):
    early = run(as_of="2026-11-14", tickets=[ticket()], scans=scans)
    assert only(early)["verdict"] == verdict and early["proven"]["total"] == 0
    late = run(as_of="2026-11-17", tickets=[ticket()], scans=scans)
    assert (late["proven"]["met"], late["proven"]["total"]) == (0, 1)


def test_the_first_correction_names_every_ticket_that_moved_the_figure():
    r = run(tickets=[ticket(opened="2026-11-01", closed="2026-11-14")],
            scans=["2026-10-20,a1,yes,V1", "2026-11-15,a1,yes,"])
    assert [(s["met"], s["total"]) for s in r["steps"][:2]] == [(1, 1), (0, 1)]
    assert r["steps"][1]["tickets"] == ["T1"]
    r = run(tickets=[ticket("T1", opened="2026-10-01", closed="2026-10-10"), ticket("T2")])
    assert r["steps"][1]["tickets"] == ["T1", "T2"]


def test_a_failed_retest_is_called_a_retest():
    f = only(run(tickets=[ticket(check="manual")], retests=["T1,2026-11-12,fail"]))
    assert "retest on 2026-11-12" in f["why"]


def test_a_shortened_timeline_says_so():
    scans = [f"2026-11-{d:02d},a1,yes,V1" for d in range(1, 30)]
    f = only(run(tickets=[ticket()], scans=scans))
    assert any("not shown" in e["what"] for e in f["timeline"])


def test_whenever_a_correction_moves_the_figure_it_names_a_ticket():
    rng = random.Random(7)

    def day():
        return (date(2026, 9, 1) + timedelta(days=rng.randrange(100))).isoformat()

    for _ in range(400):
        tickets = []
        for i in range(rng.randrange(1, 7)):
            opened, closed = sorted([day(), day()])
            tickets.append(ticket(f"T{i}", rng.choice(["a1", "a2"]), rng.choice(["V1", "V2"]),
                                  rng.choice(["high", "critical"]), rng.choice(["high", "critical"]),
                                  rng.choice(["auth", "remote", "manual"]), opened,
                                  rng.choice(["open", "closed", "closed", "accepted"]), closed,
                                  rng.choice(["fixed", "false_positive", "retired"]), rng.choice(["", "", day()])))
        scans = [f"{day()},{rng.choice(['a1', 'a2'])},{rng.choice(['yes', 'failed'])},{rng.choice(['', 'V1', 'V2'])}"
                 for _ in range(rng.randrange(8))]
        retests = [f"T{rng.randrange(6)},{day()},{rng.choice(['pass', 'fail'])}" for _ in range(rng.randrange(5))]
        retired = rng.choice(["", day()])
        steps = run(as_of=day(), tickets=tickets, scans=scans, retests=retests, assets=[f"a1,Ops,no,{retired}"])["steps"]
        for before, after in pairwise(steps):
            if (before["met"], before["total"]) != (after["met"], after["total"]):
                assert after["tickets"], (after["key"], tickets, scans)
