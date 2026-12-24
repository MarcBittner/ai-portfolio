"""Every expected number here was worked out on paper first; the working is in the comments."""
import pytest

from seatplanner import plan
from seatplanner.demand import count_visits, needs
from seatplanner.model import Office, Rules, Scenario, Seat
from seatplanner.tickets import parse_tickets

HEAD = "ticket_id,office,category,opened,priority,worked,minutes\n"


def test_one_visit_clears_everything_open_and_the_next_deadline_starts_the_next_visit():
    # Mon stopped (due Tue), Tue routine, Thu stopped (due Fri): drive out Tue and Fri.
    log = [(0, True), (1, False), (3, True)]
    assert count_visits(log, 1, 5) == 2
    # Three days allowed: Monday's ticket is due Thursday, when all three are open.
    assert count_visits(log, 3, 5) == 1
    # Routine work alone waits its five days: Mon and Tue share next Monday's visit.
    assert count_visits([(0, False), (1, False)], 1, 5) == 1
    assert count_visits([], 1, 5) == 0


def test_assignment_beats_taking_the_biggest_saving_first():
    # 10 hours free. A saves 300 in 6 h; B saves 260 in 5 h; C saves 250 in 5 h.
    # Taking A first leaves 4 h, too few for B or C: 300. B and C together: 510.
    choices = {"A": (300, {"H": (6, 0)}), "B": (260, {"H": (5, 0)}), "C": (250, {"H": (5, 0)})}
    assert plan.assign(choices, {"H": 10}) == {"A": None, "B": "H", "C": "H"}
    assert plan.assign(choices, {"H": 16})["A"] == "H"
    assert plan.assign(choices, {"H": 0}) == {"A": None, "B": None, "C": None}


# Three offices. Seat today in Oak (100 people). Elm and Fir have nobody.
# Oak to Elm 60 miles (1 h), Elm to Fir 60 miles (1 h), Oak to Fir 240 miles (4 h, out of range).
MILES = {frozenset(("Oak", "Elm")): 60, frozenset(("Elm", "Fir")): 60, frozenset(("Oak", "Fir")): 240}
OFFICES = [Office(office="Oak", lat=0, lon=0, people=100), Office(office="Elm", lat=0, lon=0, people=50),
           Office(office="Fir", lat=0, lon=0, people=50)]


def miles(a, b):
    return MILES[frozenset((a.office, b.office))]


def world(**rules):
    """Two weeks. Per week: Oak 2 h hands and 10 h walk-ups; Elm and Fir 3 h hands and one stopped ticket each."""
    rows = ["1,Oak,Printer hardware,2026-09-14,Low,on site,240",
            "2,Oak,Outlook and Teams,2026-09-14,Low,on site,1200",
            "3,Elm,Printer hardware,2026-09-14,High,on site,180", "4,Elm,Printer hardware,2026-09-21,High,on site,180",
            "5,Fir,Printer hardware,2026-09-14,High,on site,180", "6,Fir,Printer hardware,2026-09-21,High,on site,180"]
    base = {"stopped_days": 1, "routine_days": 5, "partner_days": 2, "max_drive": 2.5, "load": 100,
            "walkups_to_desk": 50, "desk_spare": 20, "seat_cost": 52000, "mile_cost": 1, "callout": 200,
            "partner_hour": 100, "lost_day": 500, "desk_hour": 40, "ship_cost": 50, "min_saving": 5000, "growth": 0,
            "gap_weeks": 8}
    return Scenario(offices=OFFICES, team=[Seat(seat="S1", home="Oak", hours=30)], leaver="S1",
                    tickets_csv=HEAD + "\n".join(rows), rules=Rules(**{**base, **rules}))


def test_need_separates_hands_from_walk_ups():
    s = world()
    log = parse_tickets(s.tickets_csv, s.offices)
    n = needs(s, log)
    assert (n["Oak"].hands, n["Oak"].walkups, n["Oak"].onsite) == (2, 10, 2)
    assert (n["Elm"].hands, n["Elm"].visits, n["Elm"].stopped) == (3, 1, 1)
    # Oak's walk-ups are 0.1 h a person, so a new technician in Elm (50 people) would draw 5 h.
    assert n["Elm"].walkups_if_seated == 5


def test_yearly_cost_of_every_option_matches_the_paper_sum():
    out = plan.decide(world(), miles)
    by = {o["city"]: o for o in out["options"]}
    # Partner, per far office and week: 1 call-out 200 + 2 further hours 200 + 1 stopped day 500 = 900.
    # Partner in Oak: one 4 h routine visit in two weeks: 0.5 x 200 + (2 - 0.5) x 100 = 250.
    # Oak seat: drives to Elm, 120 miles = 120. Fir on partner 900. Desk takes 5 h = 200. 1220 a week.
    assert by["Oak"]["yearly"] == pytest.approx(52000 + 52 * 1220)
    # Elm seat: drives to Fir 120 and to Oak every second week 60. Desk takes all 10 h of Oak = 400. 580 a week.
    assert by["Elm"]["yearly"] == pytest.approx(52000 + 52 * 580)
    # Elm seat hours: 3 own + 2.5 kept walk-ups + Fir 3 + 2 driving + Oak 2 + 1 driving = 13.5
    assert by["Elm"]["hubs"][0]["used"] == pytest.approx(13.5)
    # Fir seat: drives to Elm 120; Oak on partner 250; desk 400.
    assert by["Fir"]["yearly"] == pytest.approx(52000 + 52 * 770)
    # Closed: 900 + 900 + 250 + 400.
    assert by[None]["yearly"] == pytest.approx(52 * 2450)
    assert out["advice"]["city"] == "Elm" and out["advice"]["kind"] == "move"


def test_full_help_desk_blocks_the_move_and_room_brings_it_back():
    # Moving to Elm sends 10 h of walk-ups to the desk; keeping Oak sends 5 h.
    out = plan.decide(world(desk_spare=6), miles)
    assert out["advice"]["kind"] == "refill" and out["advice"]["city"] == "Oak"
    assert out["advice"]["blocked"]["city"] == "Elm"
    assert "4.0 h" in out["advice"]["blocked"]["why"]
    assert plan.decide(world(desk_spare=10), miles)["advice"]["city"] == "Elm"


def test_a_small_saving_does_not_move_a_seat():
    # Elm saves 52 x (1220 - 580) = 33,280 a year.
    assert plan.decide(world(min_saving=33280), miles)["advice"]["city"] == "Elm"
    assert plan.decide(world(min_saving=33281), miles)["advice"]["city"] == "Oak"


def test_a_cheap_punctual_partner_closes_the_seat():
    out = plan.decide(world(partner_days=1, callout=50, partner_hour=50), miles)
    # Partner is now 150 a far office and 100 in Oak: 52 x 800 = 41,600, under the salary alone.
    assert out["advice"]["kind"] == "close" and out["advice"]["city"] is None


def test_hub_that_cannot_do_its_own_office_is_refused():
    s = world()
    s.team[0].hours = 5
    # Oak alone needs 2 + 5 = 7 h; Elm 3 + 2.5 = 5.5 h; Fir the same. Only closing passes.
    out = plan.decide(s, miles)
    assert out["advice"]["kind"] == "close"
    assert next(o for o in out["options"] if o["city"] == "Oak")["short"] == pytest.approx(2)


def test_when_nothing_passes_it_says_so_and_names_the_least_bad():
    out = plan.decide(world(desk_spare=0, walkups_to_desk=100), miles)
    assert out["advice"]["passes"] is False
    assert "No option passes" in out["advice"]["title"]


def test_without_a_leaver_it_prices_one_more_seat():
    s = world()
    s.leaver = None
    out = plan.decide(s, miles)
    # Oak stays. A second seat in Fir saves the 900 partner bill and leaves Elm at 120: 46,800 against 52,000.
    assert out["advice"]["kind"] == "none"
    s.rules.lost_day = 1500
    # Fir's partner bill is now 1,900 a week: 98,800 against 52,000.
    assert plan.decide(s, miles)["advice"]["kind"] == "add"


def test_shipping_a_part_removes_the_visit():
    s = world()
    s.playbook = {"Printer hardware": "ship"}
    n = needs(s, parse_tickets(s.tickets_csv, s.offices))
    assert (n["Elm"].hands, n["Elm"].visits, n["Elm"].ships) == (0, 0, 1)


def test_an_office_left_to_the_partner_says_why():
    s = world()
    s.team[0].hours = 11
    # Oak 2 + 5 = 7 h, 4 h left; Elm needs 3 + 2 driving = 5 h.
    oak = next(o for o in plan.decide(s, miles)["options"] if o["city"] == "Oak")
    row = {r["office"]: r for r in oak["offices"]}
    assert row["Elm"]["from"] is None and "4.0 h left" in row["Elm"]["why"]
    assert "2.5 h" in row["Fir"]["why"]


def test_the_saving_is_split_into_money_paid_out_and_working_time():
    out = plan.decide(world(), miles)
    # Paid out a week, Oak: mileage 120 + partner 400. Elm: mileage 180. Down 340, 17,680 a year.
    # Working time, Oak: lost day 500 + desk 200. Elm: desk 400. Down 300, 15,600 a year. Together 33,280.
    text = " ".join(out["advice"]["reasons"])
    assert "Money paid out falls by $17,680 a year" in text and "falls by $15,600" in text
    # Elm in full: 52,000 + 52 x 180 paid, 52 x 400 time.
    assert "$61,360 is paid out and $20,800 is working time" in out["note"]


def test_a_short_export_is_called_short():
    # The small world holds two weeks of tickets.
    assert any("only 2 weeks" in r for r in plan.decide(world(), miles)["advice"]["reasons"])
