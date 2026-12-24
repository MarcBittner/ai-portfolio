"""P2 has 480 support minutes, P3 has 1200, P1 has 240 around the clock. Tue 3 Nov 2026 is an ordinary day."""
import random
from datetime import datetime, timedelta


def kinds(result, open_only=True):
    return [f["kind"] for f in result["findings"] if not (open_only and f["accepted"])]


def fid(result, kind):
    return next(f["id"] for f in result["findings"] if f["kind"] == kind)


HELLO = ("2026-11-03 08:10", "tech", "message")


def test_a_plain_ticket_is_met_on_the_last_minute_and_missed_one_later(run):
    on_time = run("2026-11-03 08:00", "P2", [HELLO, ("2026-11-03 16:00", "tech", "status", "Resolved")])
    late = run("2026-11-03 08:00", "P2", [HELLO, ("2026-11-03 16:01", "tech", "status", "Resolved")])
    assert (on_time["resolution"]["result"], on_time["resolution"]["used"]) == ("met", 480)
    assert (late["resolution"]["result"], late["resolution"]["used"]) == ("missed", 481)
    assert kinds(late) == ["over_target"]


def test_waiting_on_user_stops_the_clock_when_the_user_was_asked(run):
    # 08:00-09:00 runs (60). Asked 09:00, answered Wed 09:00. Runs 09:00-14:00 (300). Total 360.
    r = run("2026-11-03 08:00", "P2", [
        ("2026-11-03 09:00", "tech", "message"), ("2026-11-03 09:00", "tech", "status", "Waiting on user"),
        ("2026-11-04 09:00", "user", "message"), ("2026-11-04 09:00", "tech", "status", "In progress"),
        ("2026-11-04 14:00", "tech", "status", "Resolved")])
    assert (r["resolution"]["result"], r["resolution"]["used"], kinds(r)) == ("met", 360, [])


UNASKED = [HELLO, ("2026-11-03 10:00", "tech", "status", "Waiting on user"),
           ("2026-11-04 10:00", "tech", "status", "In progress"), ("2026-11-04 12:00", "tech", "status", "Resolved")]


def test_waiting_on_user_without_a_question_keeps_the_clock_running(run):
    # The only message was 110 minutes before the pause. 120 + 600 + 120 = 840 of 480.
    r = run("2026-11-03 08:00", "P2", UNASKED)
    assert (r["resolution"]["result"], r["resolution"]["used"]) == ("missed", 840)
    assert kinds(r) == ["no_question"] and r["findings"][0]["minutes"] == 600
    # 480 minutes are gone on Tuesday at 16:00.
    assert r["resolution"]["breach_at"] == "Tue 3 Nov 16:00"


def test_accepting_the_evidence_gives_the_pause_back_and_withdrawing_takes_it_again(run):
    first = run("2026-11-03 08:00", "P2", UNASKED)
    given = run("2026-11-03 08:00", "P2", UNASKED, accepted=[fid(first, "no_question")])
    assert (given["resolution"]["result"], given["resolution"]["used"]) == ("met", 240)
    assert run("2026-11-03 08:00", "P2", UNASKED) == first
    assert first["findings"][0]["decisive"] is True


def test_the_clock_starts_again_when_the_user_answers(run):
    # 60 runs, asked 09:00, answered 11:00, picked up Wed 11:00: 600 idle minutes run. Then 60 to resolve: 720.
    r = run("2026-11-03 08:00", "P2", [
        ("2026-11-03 09:00", "tech", "message"), ("2026-11-03 09:00", "tech", "status", "Waiting on user"),
        ("2026-11-03 11:00", "user", "message"), ("2026-11-04 11:00", "tech", "status", "In progress"),
        ("2026-11-04 12:00", "tech", "status", "Resolved")])
    assert (r["resolution"]["result"], r["resolution"]["used"], kinds(r)) == ("missed", 720, ["answered"])


def test_a_second_question_stops_the_clock_again(run):
    # Runs 08-09 (60), paused 09-11, runs 11-12 (60), paused 12:00 to Wed 12:00, runs 12-13 (60). Total 180.
    r = run("2026-11-03 08:00", "P2", [
        ("2026-11-03 09:00", "tech", "message"), ("2026-11-03 09:00", "tech", "status", "Waiting on user"),
        ("2026-11-03 11:00", "user", "message"), ("2026-11-03 12:00", "tech", "message"),
        ("2026-11-04 12:00", "tech", "status", "In progress"), ("2026-11-04 13:00", "tech", "status", "Resolved")])
    assert (r["resolution"]["result"], r["resolution"]["used"]) == ("met", 180)


def test_waiting_on_vendor_needs_a_case_number(run):
    def ticket(ref):
        return [HELLO, ("2026-11-03 09:00", "tech", "status", "Waiting on vendor", ref),
                ("2026-11-04 09:00", "tech", "status", "In progress"),
                ("2026-11-04 10:00", "tech", "status", "Resolved")]
    assert run("2026-11-03 08:00", "P2", ticket("CASE-88"))["resolution"]["used"] == 120
    without = run("2026-11-03 08:00", "P2", ticket(""))
    assert (without["resolution"]["used"], kinds(without)) == (720, ["no_case"])


def test_on_hold_is_not_a_pause(run):
    r = run("2026-11-03 08:00", "P2", [HELLO, ("2026-11-03 09:00", "tech", "status", "On hold"),
                                       ("2026-11-04 09:00", "tech", "status", "Resolved")])
    assert (r["resolution"]["used"], kinds(r)) == (660, ["hold"])


def test_lowering_the_priority_needs_approval(run):
    def ticket(ref):
        return [HELLO, ("2026-11-03 15:00", "tech", "priority", "P3", ref),
                ("2026-11-04 10:00", "tech", "status", "Resolved")]
    # 600 + 120 = 720: over P2's 480, inside P3's 1200.
    without = run("2026-11-03 08:00", "P2", ticket(""))
    assert (without["resolution"]["result"], without["resolution"]["target"]) == ("missed", 480)
    assert kinds(without) == ["downgrade"]
    assert run("2026-11-03 08:00", "P2", ticket("APR-7"))["resolution"]["result"] == "met"
    given = run("2026-11-03 08:00", "P2", ticket(""), accepted=[fid(without, "downgrade")])
    assert given["resolution"]["result"] == "met"


def test_an_approval_after_the_target_ran_out_does_not_rescue_the_ticket(run):
    r = run("2026-11-03 08:00", "P2", [HELLO, ("2026-11-03 17:00", "tech", "priority", "P3", "APR-7"),
                                       ("2026-11-04 10:00", "tech", "status", "Resolved")])
    assert (r["resolution"]["result"], r["resolution"]["target"]) == ("missed", 480)


def test_a_raised_priority_starts_a_fresh_clock(run):
    # Raised to P1 on Wed 08:00. 240 minutes around the clock end at 12:00.
    events = [HELLO, ("2026-11-04 08:00", "user", "priority", "P1"), ("2026-11-04 11:00", "tech", "status", "Resolved")]
    r = run("2026-11-03 08:00", "P3", events)
    assert (r["resolution"]["result"], r["resolution"]["used"], r["resolution"]["target"]) == ("met", 180, 240)


REOPENED = [HELLO, ("2026-11-03 10:00", "tech", "status", "Resolved"),
            ("2026-11-05 10:00", "user", "status", "In progress"), ("2026-11-05 17:00", "tech", "status", "Resolved")]


def test_a_reopened_ticket_carries_its_clock_on(run):
    # 120 before the first fix, nothing while resolved, 420 after: 540 of 480.
    r = run("2026-11-03 08:00", "P2", REOPENED)
    assert (r["resolution"]["result"], r["resolution"]["used"], kinds(r)) == ("missed", 540, ["reopened"])
    given = run("2026-11-03 08:00", "P2", REOPENED, accepted=[fid(r, "reopened")])
    assert (given["resolution"]["result"], given["resolution"]["used"]) == ("met", 120)


def test_reopening_after_the_reopen_period_leaves_the_first_fix_standing(run):
    r = run("2026-11-03 08:00", "P2", [
        HELLO, ("2026-11-03 10:00", "tech", "status", "Resolved"), ("2026-11-12 10:00", "user", "status", "In progress"),
        ("2026-11-20 17:00", "tech", "status", "Resolved")])
    assert (r["resolution"]["result"], r["resolution"]["used"], kinds(r)) == ("met", 120, [])


def test_an_automatic_reply_is_not_a_response(run):
    # P2 allows 60 minutes. The first person wrote after 180.
    r = run("2026-11-03 08:00", "P2", [
        ("2026-11-03 08:01", "system", "message"), ("2026-11-03 11:00", "tech", "message"),
        ("2026-11-03 12:00", "tech", "status", "Resolved")])
    assert (r["response"]["result"], r["response"]["used"], kinds(r)) == ("missed", 180, ["auto_reply"])
    given = run("2026-11-03 08:00", "P2", [
        ("2026-11-03 08:01", "system", "message"), ("2026-11-03 11:00", "tech", "message"),
        ("2026-11-03 12:00", "tech", "status", "Resolved")], accepted=[fid(r, "auto_reply")])
    assert (given["response"]["result"], given["response"]["used"]) == ("met", 1)


def test_an_open_ticket_past_its_target_counts_as_missed(run):
    r = run("2026-11-03 08:00", "P2", [HELLO], reported=("met", ""))
    assert r["resolution"]["result"] == "missed" and kinds(r) == ["left_out"]


def test_a_ticket_counts_once_in_the_month_its_target_ran_out(run):
    # Opened Thu 29 Oct 08:00, P2 runs out at 16:00 that day; fixed in November. It belongs to October.
    r = run("2026-10-29 08:00", "P2", [("2026-10-29 08:10", "tech", "message"),
                                       ("2026-11-03 10:00", "tech", "status", "Resolved")], reported=("met", "met"))
    assert r["resolution"]["result"] == "other_month"


def test_an_exclusion_needs_a_reason_the_contract_knows(run):
    closed = [HELLO, ("2026-11-04 12:00", "tech", "status", "Closed as duplicate", "T-9")]
    unknown = run("2026-11-03 08:00", "P2", closed, reported=("excluded", "excluded"))
    assert (unknown["resolution"]["result"], kinds(unknown)) == ("missed", ["exclusion"])
    real = run("2026-11-03 08:00", "P2", closed, reported=("excluded", "excluded"), others=["T-9"])
    assert (real["resolution"]["result"], kinds(real)) == ("excluded", [])
    cancelled = run("2026-11-03 08:00", "P2", [HELLO, ("2026-11-03 09:00", "user", "status", "Cancelled")],
                    reported=("excluded", "excluded"))
    assert cancelled["resolution"]["result"] == "excluded"


def test_a_mistake_against_the_provider_is_corrected_too(run):
    # Wed 25 Nov 14:00-18:00 is 240, two holidays and a weekend are 0, Mon 30 Nov 08:00-10:00 is 120.
    r = run("2026-11-25 14:00", "P2", [("2026-11-25 14:10", "tech", "message"),
                                       ("2026-11-30 10:00", "tech", "status", "Resolved")], reported=("met", "missed"))
    assert (r["resolution"]["result"], r["resolution"]["used"], kinds(r)) == ("met", 360, ["in_favour"])


def test_a_ruling_that_changes_nothing_is_not_called_decisive(run):
    # Two bad pauses of 600 minutes each: giving back one leaves the ticket over target.
    r = run("2026-11-03 08:00", "P2", [
        HELLO, ("2026-11-03 10:00", "tech", "status", "On hold"), ("2026-11-04 10:00", "tech", "status", "In progress"),
        ("2026-11-04 11:00", "tech", "status", "Waiting on vendor"), ("2026-11-05 11:00", "tech", "status", "In progress"),
        ("2026-11-05 12:00", "tech", "status", "Resolved")])
    assert [(f["kind"], f["decisive"]) for f in r["findings"]] == [("hold", False), ("no_case", False)]


def test_a_result_the_provider_never_reported_is_explained(run):
    r = run("2026-11-03 08:00", "P2", [HELLO, ("2026-11-03 09:00", "tech", "status", "Resolved")], reported=("met", ""))
    assert r["changed"] and kinds(r) == ["differs"]


def test_any_history_gives_a_consistent_answer(run):
    """Seeded random histories: the strip adds up to the clock, and accepting every point never costs the provider."""
    rng = random.Random(7)
    for _ in range(400):
        moment, events = datetime(2026, 11, 3, 8), []
        for _ in range(rng.randint(0, 9)):
            moment += timedelta(minutes=rng.choice([0, 5, 25, 90, 600, 2000]))
            by, kind = rng.choice(["tech", "user", "system", "it"]), rng.choice(["message", "status", "status", "priority"])
            value = {"message": "", "priority": rng.choice(["P1", "P2", "P3", "P4"]), "status": rng.choice([
                "In progress", "Waiting on user", "Waiting on vendor", "On hold", "Resolved", "Closed", "Cancelled",
                "Closed as duplicate", "Parked"])}[kind]
            events.append((f"{moment:%Y-%m-%d %H:%M}", by, kind, value, rng.choice(["", "", "X-1"])))
        said = [rng.choice(["met", "missed", "excluded", ""]) for _ in range(2)]
        case = {"opened": "2026-11-03 08:00", "priority": rng.choice(["P1", "P2", "P3"]), "events": events,
                "today": "2026-12-20", "reported": said}
        r = run(**case)
        assert sum(s["minutes"] for s in r["timeline"] if s["runs"]) == r["resolution"]["used"], events
        assert r["findings"] or not r["changed"], events
        given = run(**case, accepted=[f["id"] for f in r["findings"] if f["can_accept"]])
        if r["resolution"]["result"] == "met":
            assert given["resolution"]["result"] != "missed", events
