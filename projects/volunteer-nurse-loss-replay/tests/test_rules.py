"""One rule a test: the status words, the traps, who is one nurse, and waiting against lost."""

from datetime import date

from nurses import d, nurse

from nurseloss.journey import read
from nurseloss.people import group

DONE = dict(form=d(3, 2), interview=d(3, 16), license=d(4, 13), refs=d(5, 1), ready=d(5, 7))


def answer(record):
    r = read(record)
    return r.step, r.outcome


def sizes(*records, confirmed=()):
    return sorted(len(unit) for unit in group(list(records), list(confirmed)).units)


def test_one_dutch_word_covers_two_steps():
    r = read(nurse("a", "nl", form=d(3, 2), interview=d(3, 16), license=d(4, 13), ready=d(5, 7)))
    assert r.ends["references"] == r.ends["dates"] == d(5, 7)


def test_unknown_status_is_not_guessed():
    record = nurse("a", form=d(3, 2))
    record.history.append((d(3, 9), "Parked"))
    r = read(record)
    assert r.left_out == "status not known" and r.unknown == ["Parked"]


def test_not_a_nurse_is_left_out():
    assert read(nurse("a", role="Electrician", form=d(3, 2))).left_out == "not a nurse"


def test_waiting_is_not_lost():
    assert answer(nurse("a", heard=d(10, 1), form=d(9, 2))) == ("interview", "waiting")
    assert answer(nurse("a", heard=d(9, 1), form=d(8, 2))) == ("interview", "silent")


def test_sixty_days_is_the_line():
    assert answer(nurse("a", heard=date(2026, 9, 17), form=d(9, 2)))[1] == "waiting"
    assert answer(nurse("a", heard=date(2026, 9, 16), form=d(9, 2)))[1] == "silent"


def test_set_back_and_forward_on_one_day_is_nothing():
    record = nurse("a", form=d(3, 2), interview=d(3, 16), license=d(4, 13))
    record.history += [(d(4, 20), "Candidate withdrew"), (d(4, 20), "PIN checked")]
    r = read(record)
    assert (r.step, r.outcome, r.ends["license"]) == ("references", "waiting", d(4, 13))


def test_step_finished_after_giving_up_does_not_move_her_on():
    r = read(nurse("a", form=d(3, 2), interview=d(3, 16), withdrawn=d(4, 1), license=d(4, 13)))
    assert (r.step, r.outcome, r.ends["license"]) == ("license", "gave_up", d(4, 13))


def test_check_ending_on_sailing_day_counts():
    assert answer(nurse("a", form=d(9, 2), interview=d(9, 16), license=d(11, 16))) == ("references", "waiting")


def test_twins_are_not_joined():
    twin = dict(born=date(1996, 5, 11), email="family@example.org", phone="+1 555 1", last="Lindahl")
    grouped = group([nurse("a", first="Ada", **twin), nurse("b", first="Ida", **twin)], [])
    assert len(grouped.units) == 2 and len(grouped.waiting) == 1


def test_new_last_name_same_birthday_and_telephone():
    same = dict(first="Helen", born=date(1988, 2, 19), phone="+44 7700 1", number="SAMPLE-GB-1")
    assert sizes(nurse("a", last="Murray", **same), nurse("b", last="Okoro", **same)) == [2]


def test_a_name_alone_joins_nothing():
    a = nurse("a", first="Anna", last="de Vries", born=date(1979, 8, 2))
    b = nurse("b", first="Anna", last="de Vries", born=date(1993, 12, 14))
    grouped = group([a, b], [])
    assert len(grouped.units) == 2 and len(grouped.waiting) == 1


def test_two_states_and_two_countries_are_one_nurse():
    same = dict(first="Dolores", last="Banks", born=date(1981, 3, 27), email="d@example.org")
    assert sizes(nurse("a", register="US-TX", **same), nurse("b", register="US-CO", **same),
                 nurse("c", register="NL", **same)) == [3]


def test_accent_and_van_der_written_three_ways():
    same = dict(born=date(1985, 6, 30), phone="+31 6 1")
    records = [nurse("a", first="Renée", last="van der Berg", register="NL", **same),
               nurse("b", first="Renee", last="Vanderberg", register="GB", **same),
               nurse("c", first="Renee", last="Berg, van der", register="US-NY", email="x@example.org", **same)]
    assert sizes(*records) == [3]


def test_same_license_and_another_birthday_waits_for_a_person():
    same = dict(first="Keisha", last="Obi", number="SAMPLE-GB-9")
    grouped = group([nurse("a", born=date(1991, 3, 7), **same), nurse("b", born=date(1991, 7, 3), **same)], [])
    assert len(grouped.units) == 2 and len(grouped.waiting) == 1


def test_a_confirmed_pair_is_counted_once_and_keeps_its_records():
    a = nurse("a", first="Joy", last="Adeyemi")
    b = nurse("b", first="Joy", last="Adeyemi", register="US-WA")
    before = (a.email, b.email)
    assert sizes(a, b, confirmed=[("a", "b", "R. Holloway", "2026-12-14")]) == [2]
    assert (a.email, b.email) == before
