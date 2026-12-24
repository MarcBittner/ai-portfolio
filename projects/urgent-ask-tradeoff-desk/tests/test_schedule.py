"""Every date below was worked out on paper first. Six focus hours a day, approval is 15 percent rounded up."""
import pytest
from pydantic import ValidationError

from askdesk.engine import run
from askdesk.model import Scenario
from helpers import item, person, plan, ships

Q, L = "qualified", "learning"
A, B = person("a", Identity=Q), person("b", Identity=Q)


def go(p):
    return run(p, Scenario.of(p))


def test_work_then_approval_by_someone_else_then_release():
    # 12 h: Mon, Tue. 2 h approval by the other person: Wed. Release: Thu 14 Jan.
    r = go(plan([A, B], [item("x", "2027-01-14", ("Identity", 12))]))
    task = r["items"][0]["tasks"][0]
    assert ships(r) == {"x": "2027-01-14"} and r["items"][0]["status"] == "held"
    assert {task["author"], task["approver"]} == {"a", "b"}


def test_only_one_qualified_person_can_never_ship_because_nobody_else_may_approve():
    r = go(plan([A, person("c", Identity=L)], [item("x", "2027-03-01", ("Identity", 12))]))
    x = r["items"][0]
    assert x["ship"] is None and x["status"] == "blocked"
    assert "A is the only person qualified in Identity" in x["why"][0]


def test_third_piece_of_work_queues_behind_the_same_two_people():
    # x: a Mon-Tue, b approves 2 h Wed. y: b Mon-Tue, a approves 2 h Wed. Both ship Thu 14.
    # z: 4 h left Wed, 6 Thu, 2 Fri; approved Mon 18; ships Tue 19.
    r = go(plan([A, B], [item(i, "2027-01-14", ("Identity", 12)) for i in "xyz"]))
    assert ships(r) == {"x": "2027-01-14", "y": "2027-01-14", "z": "2027-01-19"}
    z = r["items"][2]
    assert z["status"] == "late" and z["late_days"] == 3
    assert "Work x" in " ".join(z["why"]) and "12 h" in " ".join(z["why"])


def test_release_waits_for_the_freeze_to_end_and_says_so():
    p = plan([A, B], [item("x", "2027-01-14", ("Identity", 12))],
             freezes=[{"start": "2027-01-13", "end": "2027-01-15", "reason": "Quarter close"}])
    x = go(p)["items"][0]
    assert x["ship"] == "2027-01-18" and "Quarter close" in " ".join(x["why"])


def test_holiday_out_and_on_call_take_the_hours_they_should():
    # Out the week of the 11th, holiday on the 18th, on call (2 h a day) the week of the 18th for a.
    # b is qualified too but has no hours at all in the first two weeks.
    a = person("a", out=["2027-01-11"], oncall=["2027-01-18"], Identity=Q)
    b = person("b", out=["2027-01-11", "2027-01-18"], Identity=Q)
    # a: Tue 19 2, Wed 2, Thu 2, Fri 2 = 8, Mon 25 4 more = 12. b approves Tue 26, ships Wed 27.
    r = go(plan([a, b], [item("x", "2027-01-27", ("Identity", 12))], holidays=["2027-01-18"]))
    assert ships(r)["x"] == "2027-01-27"


def test_later_task_starts_the_day_after_the_first_is_approved():
    # Data 6 h Mon, approved Tue. Identity 6 h Wed, approved Thu. Ships Fri 15.
    team = [A, B, person("d", Data=Q), person("e", Data=Q)]
    r = go(plan(team, [item("x", "2027-01-15", ("Data", 6), ("Identity", 6, ["x1"]))]))
    assert ships(r)["x"] == "2027-01-15"


def test_coaching_makes_a_second_approver_and_costs_both_people_hours():
    # 12 h together: Mon, Tue. x: Wed, Thu. Approved Fri. Ships Mon 18.
    p = plan([A, person("c", Identity=L)], [item("x", "2027-01-18", ("Identity", 12))], coaching_hours=12,
             pairings=[{"discipline": "Identity", "mentor": "a", "learner": "c"}])
    r = go(p)
    assert ships(r)["x"] == "2027-01-18" and r["summary"]["coaching_hours"] == 24


def test_partner_can_do_the_work_after_onboarding_but_not_approve():
    # Onboarding is 5 days. Partner Mon 18, Tue 19. a approves Wed 20. Ships Thu 21. 12 h at 165 = 1980.
    p = plan([A], [item("x", "2027-01-21", ("Identity", 12))], partners=[{"item": "x", "discipline": "Identity"}])
    r = go(p)
    assert ships(r)["x"] == "2027-01-21" and r["summary"]["cost"] == 1980
    nobody = plan([person("c", Identity=L)], [item("x", "2027-01-21", ("Identity", 12))],
                  partners=[{"item": "x", "discipline": "Identity"}])
    blocked = go(nobody)["items"][0]
    assert blocked["status"] == "blocked" and "partner may not approve" in blocked["why"][0]


def test_work_that_waits_for_a_paused_item_is_blocked():
    x = item("x", "2027-01-20", ("Identity", 6), state="paused")
    r = go(plan([A, B], [x, item("y", "2027-01-20", ("Identity", 6, ["x"]))]))
    y = r["items"][1]
    assert y["status"] == "blocked" and "Work x" in y["why"][0] and "paused" in y["why"][0]


def test_nobody_is_ever_booked_past_their_hours_and_all_hours_are_accounted_for():
    items = [item(f"i{n}", "2027-03-01", ("Identity", 7 + n), ("Data", 9 + n)) for n in range(6)]
    p = plan([A, B, person("d", Data=Q, Identity=Q), person("e", Data=Q, oncall=["2027-01-18"])], items)
    r = go(p)
    assert all(w["used"] <= w["capacity"] for weeks in r["load"].values() for w in weeks)
    used = sum(w["used"] for weeks in r["load"].values() for w in weeks)
    assert used == sum(t["hours"] + t["approval_hours"] for i in r["items"] for t in i["tasks"])
    assert all(t["author"] != t["approver"] for i in r["items"] for t in i["tasks"])


@pytest.mark.parametrize("change, words", [
    (lambda i: i[0]["tasks"][0].update(after=["y1"]), "wait for each other"),
    (lambda i: i[0]["tasks"][0].update(after=["nope"]), "nope"),
    (lambda i: i[1].update(id="x"), "used twice"),
    (lambda i: i[0]["tasks"][0].update(discipline="Plumbing"), "discipline"),
])
def test_a_plan_that_cannot_be_scheduled_is_refused(change, words):
    items = [item("x", "2027-01-20", ("Identity", 6)), item("y", "2027-01-20", ("Identity", 6, ["x1"]))]
    change(items)
    with pytest.raises(ValidationError, match=words):
        plan([A, B], items)


def test_the_reason_never_blames_work_that_was_booked_later():
    # x, 8 h: a works Mon 6, Tue 2, b approves on Wed. z ranks lower and only fills a's last 4 h on Tue.
    a = person("a", Identity=Q, Security=Q)
    b, c = person("b", Identity=Q, Data=Q), person("c", focus=1, Security=Q)
    r = go(plan([a, b, c], [item("x", "2027-01-14", ("Identity", 8)), item("z", "2027-01-20", ("Security", 4))]))
    x, z = r["items"]
    assert x["tasks"][0]["author"] == z["tasks"][0]["author"] == "a" and z["tasks"][0]["finish"] == "2027-01-12"
    assert "Work z" not in " ".join(x["why"])
    assert "after 8 h on Work x" in z["why"][0]


def test_other_work_of_the_same_commitment_is_named_as_the_reason():
    # Both parts need a: b has no hours. x1 takes Mon, x2 Tue, c approves.
    p = plan([A, person("c", Data=Q, Identity=Q, focus=1)], [item("x", "2027-03-01", ("Identity", 6), ("Identity", 6))])
    assert "6 h on other work in the same commitment" in " ".join(go(p)["items"][0]["why"])


def test_a_late_day_counts_from_the_promise_even_before_the_plan_starts():
    # Promised Wed 6 Jan. Late: Thu 7, Fri 8, Mon 11 to Thu 14 = 6 working days.
    r = go(plan([A, B], [item("x", "2027-01-06", ("Identity", 12))]))
    assert ships(r) == {"x": "2027-01-14"} and r["items"][0]["late_days"] == 6


def test_work_nobody_may_approve_is_blocked_however_far_away_its_date_is():
    far = go(plan([A], [item("x", "2028-01-01", ("Identity", 6))]))["items"][0]
    assert far["status"] == "blocked" and far["late_days"] > 0
    full = go(plan([A, B], [item("x", "2028-01-01", ("Identity", 400))]))["items"][0]
    assert full["status"] == "beyond"
