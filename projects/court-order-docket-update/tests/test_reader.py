from datetime import date

from docketupdate.reader import find_dates, read_order


def ops(text):
    return [(o.action, o.key, o.date, o.days) for o in read_order(text).ops]


def test_dates_in_the_forms_courts_use():
    hits = find_dates("Friday, June 11, 2027; 9/20/2027; 2027-01-08; Sept. 8, 2027; 3rd day of May, 2027; February 30, 2027")
    assert [h.date for h in hits] == [date(2027, 6, 11), date(2027, 9, 20), date(2027, 1, 8), date(2027, 9, 8),
                                      date(2027, 5, 3), None]
    assert hits[0].weekday == 4


def test_old_date_is_not_taken_for_the_new_one():
    assert ops("Jury trial, currently set for May 17, 2027, is continued to September 20, 2027.") == [
        ("set", "trial", date(2027, 9, 20), None)]
    assert ops("The close of discovery is moved from March 12, 2027 to June 11, 2027.") == [
        ("set", "discovery_close", date(2027, 6, 11), None)]


def test_two_events_two_dates_in_one_sentence():
    assert ops("The final pretrial conference is reset to September 8, 2027 and trial to September 20, 2027.") == [
        ("set", "final_pretrial", date(2027, 9, 8), None), ("set", "trial", date(2027, 9, 20), None)]


def test_one_date_for_two_joined_events():
    got = ops("Discovery and dispositive motions are due by June 11, 2027.")
    assert {k for _, k, _, _ in got} == {"discovery_close", "dispositive"}


def test_table_lines_and_wrapped_lines():
    got = ops("Close of discovery      June 11, 2027\nDispositive motions     July 2, 2027\nThe trial is reset to\nSeptember 20, 2027.")
    assert [(k, x) for _, k, x, _ in got] == [("discovery_close", date(2027, 6, 11)), ("dispositive", date(2027, 7, 2)),
                                              ("trial", date(2027, 9, 20))]


def test_denied_and_requested_changes_are_not_orders():
    assert ops("The request to extend expert disclosures to April 19, 2027 is DENIED.") == [
        ("keep", "expert", None, None)]
    r = read_order("Plaintiff asks that trial be moved to October 4, 2027.")
    assert r.ops == []
    assert [u.date for u in r.unread] == [date(2027, 10, 4)]


def test_scope_words():
    r = read_order("All remaining deadlines, except the expert disclosures, are extended by sixty (60) days.")
    assert [(o.action, o.days, o.excepted) for o in r.ops] == [("shift_all", 60, ["expert"])]
    assert ops("All other deadlines in the Scheduling Order remain in effect.") == [("keep_all", "", None, None)]
    assert ops("All deadlines are VACATED.") == [("vacate_all", "", None, None)]
    assert ops("This action is STAYED pending arbitration.") == [("stay", "", None, None)]


def test_single_shift_vacate_and_counts():
    assert ops("The dispositive motion deadline is extended by three weeks.") == [("shift", "dispositive", None, 21)]
    assert ops("The May 17, 2027 trial date is VACATED.") == [("vacate", "trial", None, None)]
    r = read_order("Within 14 days of this Order, the parties shall file a joint status report.\nDated: January 8, 2027")
    assert [(o.action, o.key, o.days, o.anchor, o.direction) for o in r.ops] == [
        ("count", "status_report", 14, "order", "after")]
    assert r.order_date == date(2027, 1, 8)
    r = read_order("Motions in limine are due 21 days before trial.")
    assert [(o.key, o.days, o.anchor, o.direction) for o in r.ops] == [("limine", 21, "trial", "before")]


def test_order_after_the_date():
    assert ops("By March 26, 2027, the parties shall file a joint status report.") == [
        ("set", "status_report", date(2027, 3, 26), None)]


def test_what_could_not_be_read_is_reported():
    r = read_order("Discovery is extended by two months. The parties shall confer by April 9, 2027.")
    assert r.ops == []
    assert len(r.unread) == 2


def test_pretrial_is_not_trial():
    assert ops("Pretrial disclosures are due August 6, 2027.") == [("set", "pretrial_disclosures", date(2027, 8, 6), None)]
    assert ops("Trial briefs are due August 6, 2027.")[0][1] != "trial"


def test_vacated_date_is_not_read_as_a_new_setting():
    assert ops("The trial set for May 17, 2027 is hereby VACATED and will be reset by separate order.") == [
        ("vacate", "trial", None, None)]


def test_a_change_joined_to_a_rest_stays_clause_is_not_lost():
    want = [("set", "trial", date(2027, 9, 20), None), ("keep_all", "", None, None)]
    assert ops("Trial is continued to September 20, 2027, and all other deadlines remain in effect.") == want
    assert ops("All deadlines remain in effect, except that trial is reset to September 20, 2027.") == want[::-1]
    assert ops("The request to extend expert disclosures is DENIED, but trial is continued to September 20, 2027.") == [
        ("keep", "expert", None, None), want[0]]


def test_granted_request_is_an_order():
    assert ops("The request to continue trial to September 20, 2027 is GRANTED.") == [("set", "trial", date(2027, 9, 20), None)]


def test_day_counts_without_a_known_start_are_reported():
    r = read_order("Responses are due within 21 days after service.")
    assert r.ops == [] and len(r.unread) == 1
    assert ops("The parties must mediate before July 1, 2027.") == [("set", "mediation", date(2027, 7, 1), None)]


def test_long_input_is_read_in_reasonable_time():
    import time
    t = time.perf_counter()
    for text in ("x" * 12000, "June 1, 2027 trial " * 80, "All deadlines " * 850, "thirty-" * 1700, " " * 12000, "\n" * 12000, "one (1" * 2000):
        read_order(text)
    assert time.perf_counter() - t < 3


def test_a_deadline_about_another_deadline_is_not_that_deadline():
    assert ops("Responses to dispositive motions are due June 30, 2027.") == [("set", "responses", date(2027, 6, 30), None)]
    r = read_order("Objections to expert disclosures are due June 30, 2027.")
    assert r.ops == [] and len(r.unread) == 1
    got = ops("Fact discovery closes June 11, 2027. Expert discovery closes August 6, 2027.")
    assert [k for _, k, _, _ in got] == ["discovery_close", "expert_discovery"]


def test_key_for_a_name_typed_by_the_reader():
    from docketupdate.reader import key_for
    assert key_for("Defendant's expert disclosures") == "expert"
    assert key_for("Deadline for dispositive motions") == "dispositive"
    assert key_for("Hire a mediator for the trial team") == ""
