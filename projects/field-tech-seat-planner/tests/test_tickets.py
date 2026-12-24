from datetime import date

from seatplanner.model import Office
from seatplanner.tickets import business_day, parse_tickets

OFFICES = [Office(office="Oak", lat=0, lon=0, people=10)]
HEAD = "Ticket ID,Location,Category,Created Time,Priority,Resolved,Time Tracked\n"


def read(*rows, head=HEAD):
    return parse_tickets(head + "\n".join(rows), OFFICES)


def test_weekend_tickets_start_on_monday():
    friday, saturday, monday = date(2026, 9, 18), date(2026, 9, 19), date(2026, 9, 21)
    assert business_day(saturday) == business_day(monday) == business_day(friday) + 1


def test_common_export_headers_dates_and_durations_are_read():
    log = read("1,oak ,Printer hardware,9/14/2026 08:30,Urgent,On-site,1:30", "2,Oak,Dock and monitor,2026-09-15,2,onsite,45")
    assert [t.minutes for t in log.tickets] == [90, 45]
    assert [t.stopped for t in log.tickets] == [True, False]
    assert log.rejected == []


def test_bad_rows_are_named_and_the_rest_is_used():
    log = read("1,Oak,Printer hardware,2026-09-14,Low,on site,30", "1,Oak,Printer hardware,2026-09-14,Low,on site,30",
               "2,Ash,Printer hardware,2026-09-14,Low,on site,30", "3,Oak,Printer hardware,soon,Low,on site,30",
               "4,Oak,Printer hardware,2026-09-14,Low,on site,-5", "5,Oak,Printer hardware,2026-09-14,Low,remote,30",
               "6,Oak,Printer hardware,2026-09-14,Low,on site,nan")
    assert len(log.tickets) == 1 and log.remote == 1
    assert [r["line"] for r in log.rejected] == [3, 4, 5, 6, 8]
    assert "duplicate" in log.rejected[0]["reason"] and "Ash" in log.rejected[1]["reason"]


def test_missing_time_uses_the_category_median():
    log = read("1,Oak,Dock and monitor,2026-09-14,Low,on site,20", "2,Oak,Dock and monitor,2026-09-14,Low,on site,40",
               "3,Oak,Dock and monitor,2026-09-14,Low,on site,90", "4,Oak,Dock and monitor,2026-09-14,Low,on site,")
    assert log.tickets[3].minutes == 40 and log.filled == 1


def test_unknown_category_counts_as_hands_and_is_reported():
    log = read("1,Oak,Coffee machine,2026-09-14,Low,on site,20")
    assert log.unknown == ["Coffee machine"]


def test_missing_column_is_one_clear_error():
    try:
        read("1,Oak", head="Ticket ID,Location\n")
    except ValueError as e:
        assert "category" in str(e)
    else:
        raise AssertionError("accepted a file without categories")


def test_a_priority_it_does_not_know_is_reported_and_never_read_as_routine():
    log = read("1,Oak,Printer hardware,2026-09-14,Critical,on site,30", "2,Oak,Printer hardware,2026-09-14,P1,on site,30",
               "3,Oak,Printer hardware,2026-09-14,,on site,30", "4,Oak,Printer hardware,2026-09-14,Medium,on site,30")
    assert [t.stopped for t in log.tickets] == [True, False]
    assert [r["line"] for r in log.rejected] == [3, 4]
    assert "P1" in log.rejected[0]["reason"]
