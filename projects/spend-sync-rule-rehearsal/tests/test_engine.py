import time
from datetime import date

import pytest

from spendsync.engine import Teams, by_team, corrections, pairs, post, purchases, rehearse, replay, spend, summary
from spendsync.engine import test as check
from spendsync.model import CLEARING, Account, Book, Booking, Card, Line, Move, Rules
from spendsync.sample import sample

D = date.fromisoformat
ACCOUNTS = [Account(id=i, name=i, kind=k, active=i != "6115") for i, k in [
    ("1400", "asset"), ("2100", "clearing"), ("6110", "expense"), ("6115", "expense"), ("6210", "expense"), ("6220", "expense"), ("6230", "expense"), ("9999", "expense"), ("1500", "asset"), ("6130", "expense")]]
GOOD = Rules(double="matched", team="hr_on_date", key="source", cancelled="reverse", later_trips="prepaid", equipment="limit", merchants={"Air": "6210", "Soft": "6110", "Tools": "6130"})


def card(id_="C1", day="2026-12-02", kind="airline", amount=50000, **over):
    return Card(**{"id": id_, "date": day, "person": "E1", "merchant": "Air" if kind == "airline" else "Soft", "kind": kind, "amount": amount, "team": "Sales"} | over)


def trip(id_="T1", day="2026-12-01", travel="2026-12-09", amount=50000, **over):
    return Booking(**{"id": id_, "date": day, "travel": travel, "person": "E1", "supplier": "Air", "kind": "flight", "amount": amount, "team": "Sales"} | over)


def book(cards=(), bookings=(), live=None, draft=GOOD, ledger=None):
    b = Book(today="2027-01-05", period="2026-12", accounts=ACCOUNTS, cards=list(cards), bookings=list(bookings), ledger=[], draft=draft,
             live=live or Rules(merchants=GOOD.merchants),
             people=[Move(person="E1", start=d, team=t) for d, t in (("2025-01-01", "Sales"), ("2026-12-10", "Support"), ("2027-01-02", "Finance"))])
    return b.model_copy(update={"ledger": replay(b, b.live) if ledger is None else ledger})


def causes(breaks):
    return [(b["cause"], b["ref"], b["amount"]) for b in breaks]


class TestMatching:
    def test_same_person_same_cents_within_five_days(self):
        assert pairs(book([card(day="2026-12-06")], [trip()])) == {"C1": "T1"}
        assert pairs(book([card(day="2026-12-07")], [trip()])) == {}
        assert pairs(book([card(amount=50001)], [trip()])) == {}
        assert pairs(book([card(kind="hotel")], [trip()])) == {}

    def test_two_equal_flights_pair_one_to_one(self):
        # Out and back at one price: two charges, one booking in the travel tool. One charge stays a purchase of its own.
        b = book([card("C1", "2026-12-01"), card("C2", "2026-12-03")], [trip()])
        assert pairs(b) == {"C1": "T1"}
        assert [p.refs for p in purchases(b)] == [["T1", "C1"], ["C2"]]

    def test_team_on_the_day(self):
        teams = Teams(book())
        assert [teams.on("E1", D(d)) for d in ("2024-01-01", "2026-12-09", "2026-12-10", "2027-01-02")] == ["Sales", "Sales", "Support", "Finance"]


class TestChecks:
    def test_one_trip_from_two_systems_counts_twice(self):
        b = book([card()], [trip()])
        assert causes(check(b, b.ledger)) == [("trip_twice", "T1", 50000)]

    def test_dropping_every_airline_charge_loses_a_flight_bought_without_a_booking(self):
        b = book([card(), card("C2", "2026-12-03", amount=12345)], [trip()])
        naive = check(b, replay(b, GOOD.model_copy(update={"double": "travel_merchants"})))
        assert causes(naive) == [("missing", "C2", -12345)]
        assert check(b, replay(b, GOOD)) == []

    def test_todays_team_is_wrong_for_a_charge_before_the_move(self):
        b = book([card(kind="software", day="2026-12-11")])
        now = check(b, b.ledger)
        assert (now[0]["cause"], now[0]["now"], now[0]["right"]) == ("team", ["Sales"], "Support")
        assert check(b, replay(b, GOOD.model_copy(update={"team": "hr_today"})))[0]["now"] == ["Finance"]
        assert check(b, replay(b, GOOD)) == []

    def test_a_run_sent_twice_is_told_apart_from_a_trip_booked_twice(self):
        b = book([card()], [trip()])
        twice = [*b.ledger, next(x for x in b.ledger if x.ref == "C1")]
        assert causes(check(b, twice)) == [("run_twice", "T1", 50000), ("trip_twice", "T1", 50000)]

    def test_a_later_trip_is_prepaid_and_a_cancelled_one_is_nothing(self):
        b = book([], [trip(travel="2027-01-09"), trip("T2", cancelled=True, amount=700)])
        assert causes(check(b, b.ledger)) == [("later_trip", "T1", 50000), ("cancelled", "T2", 700)]
        assert check(b, replay(b, GOOD)) == []

    def test_no_account_and_a_closed_account(self):
        b = book([card(kind="software")])
        assert causes(check(b, replay(b, GOOD.model_copy(update={"merchants": {}})))) == [("unmapped", "C1", 50000)]
        assert causes(check(b, replay(b, GOOD.model_copy(update={"merchants": {"Soft": "6115"}})))) == [("account", "C1", 50000)]

    def test_hardware_is_equipment_from_the_limit_up_and_not_below(self):
        b = book([card("C1", kind="hardware", merchant="Tools", amount=250000), card("C2", kind="hardware", merchant="Tools", amount=249999)])
        assert causes(check(b, b.ledger)) == [("equipment", "C1", 250000)]
        all_equipment = GOOD.model_copy(update={"equipment": "merchant", "merchants": {"Tools": "1500"}})
        assert causes(check(b, replay(b, all_equipment))) == [("equipment", "C2", 249999)]
        assert check(b, replay(b, GOOD)) == []


    def test_a_charge_posted_in_the_wrong_month_is_found_and_moved(self):
        b = book([card(kind="software")])
        late = b.model_copy(update={"ledger": [x.model_copy(update={"period": "2027-01"}) for x in replay(b, GOOD)]})
        assert causes(check(late, late.ledger)) == [("period", "C1", 50000)]
        entries = corrections(late, replay(late, GOOD))
        assert [(e["key"], e["period"], e["net"]) for e in entries] == [("fix:C1:1", "2026-12", 50000), ("fix:C1:2", "2027-01", -50000)]
        assert all(sum(x["amount"] for x in e["lines"]) == 0 for e in entries)
        done = late.model_copy(update={"ledger": post(late, entries, "r")["ledger"]})
        assert check(done, done.ledger) == [] and corrections(done, replay(done, GOOD)) == []
        assert spend(done, done.ledger) == 50000

    def test_a_line_with_the_wrong_sign_is_not_called_a_second_run(self):
        b = book([card(kind="software")])
        wrong = [x.model_copy(update={"amount": -x.amount}) for x in replay(b, GOOD)]
        assert causes(check(b, wrong)) == [("amount", "C1", -100000)]


class TestCorrections:
    def test_the_second_copy_is_reversed_against_clearing(self):
        b = book([card()], [trip()])
        (entry,) = corrections(b, replay(b, GOOD))
        assert entry["ref"] == "C1"
        assert [(x["account"], x["amount"]) for x in entry["lines"]] == [("6210", -50000), (CLEARING, 50000)]

    def test_a_move_between_teams_needs_no_clearing(self):
        b = book([card(kind="software", day="2026-12-11")])
        (entry,) = corrections(b, replay(b, GOOD))
        assert sorted((x["team"], x["amount"]) for x in entry["lines"]) == [("Sales", -50000), ("Support", 50000)]

    def test_a_locked_month_is_corrected_in_the_open_one(self):
        b = book([card(day="2026-11-20")], [trip(day="2026-11-19", travel="2026-11-25")])
        (entry,) = corrections(b, replay(b, GOOD))
        assert (entry["period"], entry["locked"]) == ("2026-12", "2026-11")
        assert spend(b, b.ledger) == 0 and spend(b, rehearse(b, GOOD)["after"]) == -50000
        s = summary(b)
        assert (s["now"]["earlier"], s["trial"]["earlier"]) == (0, -50000)

    def test_every_entry_balances(self):
        b = sample()
        for e in corrections(b, replay(b, GOOD)):
            assert sum(x["amount"] for x in e["lines"]) == 0


class TestPosting:
    b = book([card(), card("C2", "2026-12-11", kind="software", amount=900)], [trip()])

    def test_a_run_that_breaks_off_can_be_sent_again(self):
        entries = corrections(self.b, replay(self.b, GOOD))
        first = post(self.b, entries, "r1", drop_after=1)
        assert (first["sent"], first["left"], first["dropped"]) == (1, 1, True)
        half = self.b.model_copy(update={"ledger": first["ledger"]})
        second = post(half, entries, "r2")
        assert (second["sent"], second["skipped"]) == (1, 1)
        done = self.b.model_copy(update={"ledger": second["ledger"]})
        assert check(done, done.ledger) == [] and corrections(done, replay(done, GOOD)) == []

    def test_going_back_and_forth_between_rules_is_never_skipped(self):
        b = self.b
        for rules in (GOOD, b.live, GOOD, b.live, GOOD):
            got = post(b, corrections(b, replay(b, rules)), "r")
            assert got["skipped"] == 0
            b = b.model_copy(update={"ledger": got["ledger"]})
        assert check(b, b.ledger) == []


class TestSample:
    b = sample()

    def test_the_first_screen(self):
        s = summary(self.b)
        tally = {}
        for x in s["now"]["breaks"]:
            tally[x["cause"]] = tally.get(x["cause"], 0) + 1
        assert tally == {"trip_twice": 7, "run_twice": 3, "team": 6, "unmapped": 3, "cancelled": 1, "later_trip": 2, "equipment": 1}
        assert len({x["ref"] for x in s["now"]["breaks"]}) == 17
        assert not s["ready"]

    def test_the_easy_rule_loses_two_purchases(self):
        o = summary(self.b)["options"]["double"]
        assert (o["none"]["left"], o["travel_merchants"], o["matched"]["left"]) == (7, {"left": 2, "amount": 128460 + 27690}, 0)

    def test_the_right_rules_leave_nothing(self):
        merchants = self.b.live.merchants | {"Tracewise": "6110", "Lumen Courses": "6410"}
        done = self.b.model_copy(update={"draft": GOOD.model_copy(update={"merchants": merchants})})
        s = summary(done)
        assert s["ready"] and s["trial"]["breaks"] == []
        assert sum(t["then"] for t in s["teams"]) == s["trial"]["spend"]
        assert sum(by_team(done, done.ledger).values()) == s["now"]["spend"]
        # The figures the README names: the ledger now, the ledger after the corrections, and the November part of it.
        assert (s["now"]["spend"], s["trial"]["spend"], s["trial"]["earlier"], len(s["trial"]["entries"])) == (3679495, 2131635, -48620, 20)


@pytest.mark.parametrize("change", [{"cards": [card(), card()]}, {"cards": [card(person="E9")]}, {"cards": [card(amount=0)]}, {"cards": [card(day="2027-02-01")]},
                                    {"ledger": [Line(ref="C9", key="", run="", period="2026-12", account="6110", team="x", amount=1)]}])
def test_a_book_that_makes_no_sense_is_refused(change):
    with pytest.raises(ValueError):
        Book.model_validate(book().model_dump() | {k: [x.model_dump() for x in v] for k, v in change.items()})


def test_a_full_month_is_answered_quickly():
    cards = [card(f"C{i}", amount=1000 + i % 7) for i in range(2000)]
    trips = [trip(f"T{i}", amount=1000 + i % 7) for i in range(1000)]
    b = book(cards, trips)
    start = time.monotonic()
    summary(b)
    assert time.monotonic() - start < 8
