"""Cases worked out by hand. 2 March 2026 is a Monday. US clocks go forward on 8 March, UK clocks on 29 March."""

import pytest

from coverdesk.replay import Plan, advise, replay, summarise
from coverdesk.tables import load, sample_tables

SITES = ("site,zone,staff,day_start,day_end\nLondon,Europe/London,20,09:00,18:00\n"
         "Boston,America/New_York,40,09:00,18:00\n")
TEAM = ("name,zone,start,end,skills,donor_records,on_call\n"
        "Lead,America/New_York,09:00,17:00,device/access/app,yes,yes\n")
HEAD = "id,opened,site,what,kind,impact,people,minutes,donor_records,rating\n"


def run(rows, plan=None, team=TEAM):
    data = load({"sites": SITES, "team": team, "tickets": HEAD + rows, "costs": sample_tables()["costs"]})
    return replay(data, plan or Plan())


def lost(rows, plan=None, team=TEAM):
    return [round(t.lost, 2) for t in run(rows, plan, team).tickets]


def test_london_waits_until_boston_opens():
    # 10:00 in London. Boston opens at 14:00 London time, the fix takes 30 minutes: 4.5 hours.
    assert lost("1,2026-03-03 10:00,London,Laptop,device,blocked,1,30,no,\n") == [4.5]


def test_the_gap_is_an_hour_shorter_while_only_the_us_has_changed_its_clocks():
    assert lost("1,2026-03-10 10:00,London,Laptop,device,blocked,1,30,no,\n") == [3.5]


def test_slowed_counts_a_third_and_waiting_counts_nothing_and_people_multiply():
    row = "{},2026-03-03 10:00,London,Laptop,device,{},{},30,no,\n"
    assert lost(row.format(1, "slowed", 1)) == [1.5]
    assert lost(row.format(1, "waits", 1)) == [0]
    assert lost(row.format(1, "blocked", 3)) == [13.5]


def test_evening_work_is_lost_for_two_hours_and_then_from_the_next_morning():
    # Opened 19:00 in London on Tuesday, solved Wednesday 14:30: 2 hours that evening and 09:00 to 14:30.
    # Boston is still open at 19:00 London time (14:00), so the only person is kept busy until 17:00 by a longer job.
    rows = ("1,2026-03-03 13:30,Boston,Big job,device,blocked,1,210,no,\n"
            "2,2026-03-03 19:00,London,Laptop,device,blocked,1,30,no,\n")
    assert lost(rows)[1] == 7.5


def test_a_job_that_does_not_fit_before_the_shift_ends_goes_on_the_next_day():
    # 16:40 to 17:00, then 40 minutes the next morning. Lost: 16:40 to 18:00 and 09:00 to 09:40.
    assert lost("1,2026-03-03 16:40,Boston,Laptop,device,blocked,1,60,no,\n") == [2.0]


def test_blocked_people_go_before_an_older_question():
    rows = ("1,2026-03-03 07:00,Boston,Question,app,waits,1,60,no,\n"
            "2,2026-03-03 08:00,Boston,Locked out,access,blocked,1,30,no,\n")
    r = run(rows)
    assert [t.solved_at("America/New_York") for t in r.tickets] == ["Tue 3 Mar 10:30", "Tue 3 Mar 09:30"]


NIGHT = "1,2026-03-04 02:00,Boston,Sign-in down,access,blocked,12,40,no,\n"


def test_a_night_page_is_answered_and_the_person_rests_eleven_hours():
    # 02:00 plus 20 minutes to get going plus 40 minutes: 1 hour for 12 people. Solved 03:00, back at 14:00.
    later = "2,2026-03-04 09:00,Boston,Laptop,device,blocked,1,30,no,\n"
    r = run(NIGHT + later, Plan(after="team"))
    assert [round(t.lost, 2) for t in r.tickets] == [12.0, 5.5]
    assert r.pages == {"Lead": 1}
    # Without a rota: 2 night hours and 09:00 to 09:40 for 12 people = 32, and the laptop waits until 10:10.
    assert lost(NIGHT + later) == [32.0, pytest.approx(1.17)]


def test_a_problem_that_hits_few_people_pages_nobody():
    assert run(NIGHT.replace(",12,", ",4,"), Plan(after="team", page_people=5)).pages == {}


def test_the_night_line_may_not_open_donor_records():
    donor = NIGHT.replace(",no,", ",yes,")
    assert lost(donor, Plan(after="vendor")) == lost(donor)
    r = run(donor, Plan(after="vendor", vendor_donor=True))
    assert round(r.tickets[0].lost, 2) == 12.0 and r.exposed == ["1"]


def test_the_european_desk_takes_the_morning_but_not_donor_records():
    # The desk starts at 08:00 in London.
    row = "1,2026-03-03 10:00,London,Laptop,device,blocked,1,30,{},\n"
    assert lost(row.format("no"), Plan(desk=True)) == [0.5]
    assert lost(row.format("yes"), Plan(desk=True)) == [4.5]


def test_an_app_request_waits_for_the_daily_approval_unless_the_rule_is_narrowed():
    # Requests are approved at 16:00 where the first person of the team sits. Opened 10:00 in Boston: 6.5 hours.
    row = "1,2026-03-03 10:00,Boston,New app,new app,blocked,1,30,{},\n"
    assert lost(row.format("no")) == [6.5]
    assert lost(row.format("no"), Plan(approval="donor")) == [0.5]
    assert lost(row.format("yes"), Plan(approval="donor")) == [6.5]


def test_a_weekend_ticket_waits_for_monday():
    # Saturday 11:00 in Boston: two hours, then Monday 09:00 to 09:30.
    assert lost("1,2026-03-07 11:00,Boston,Laptop,device,blocked,1,30,no,\n") == [2.5]


def test_a_ticket_nobody_may_take_is_reported_and_not_lost_from_view():
    team = TEAM.replace("device/access/app", "device")
    r = run("1,2026-03-03 10:00,Boston,Locked out,access,blocked,1,30,no,\n", team=team)
    assert r.tickets[0].solved is None and r.tickets[0].lost > 100


def test_the_reply_target_counts_working_hours_at_the_site():
    # Picked up after 4 working hours: inside an 8 hour target, outside a 3 hour one.
    data = load({"sites": SITES, "team": TEAM, "costs": sample_tables()["costs"],
                 "tickets": HEAD + "1,2026-03-03 10:00,London,Laptop,device,blocked,1,30,no,\n"})
    assert summarise(data, Plan(reply_hours=8))["replyMet"] == 1
    assert summarise(data, Plan(reply_hours=3))["replyMet"] == 0


def test_advice_puts_a_free_change_first_and_marks_a_rota_that_is_too_small():
    rows = "".join(f"{i},2026-03-{d:02} 08:00,Boston,Laptop,device,blocked,1,30,no,\n"
                   for i, d in enumerate((3, 4, 5, 10, 11, 12), 1)) + NIGHT.replace("1,", "9,", 1)
    data = load({"sites": SITES, "team": TEAM, "tickets": HEAD + rows, "costs": sample_tables()["costs"]})
    steps = advise(data, Plan())
    # Starting at 08:00 gives back an hour six times and costs nothing.
    assert (steps[0]["kind"], steps[0]["cost"]) == ("start", 0)
    rota = next(s for s in steps if s["change"].get("after") == "team")
    assert rota["breaks"] and not steps[0]["breaks"]


def test_a_gain_that_rests_on_one_ticket_is_marked_and_goes_behind_a_steady_one():
    # Starting at 07:00 instead of 09:00 gives back the hour from 09:00 for nobody but the 07:30 caller, once.
    rows = "1,2026-03-04 07:30,Boston,Laptop,device,blocked,1,30,no,\n"
    data = load({"sites": SITES, "team": TEAM, "tickets": HEAD + rows, "costs": sample_tables()["costs"]})
    step = next(s for s in advise(data, Plan()) if s["kind"] == "start")
    assert step["oneTicket"]["id"] == "1"
