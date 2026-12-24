"""Expected numbers were counted by hand from the two sample files before the code existed."""
import time

import pytest

from hrsync import check, sample
from hrsync.parse import InputError

HR = "Employee ID,First Name,Last Name,Work Email,Worker Status,Worker Type,Start Date,Last Day,Department\n"
DIR = "Email,First Name,Last Name,Employee ID,State,Last Sign-in,Created,Aliases,Department,Used By\n"
DAY = "2026-12-07"
SUSPEND = {"match": "number_email", "unknown": "suspend"}


def run(hr=None, directory=None, match="number_email", unknown="suspend", decisions=(), day=DAY, strict=True):
    s = sample.load()
    return check.evaluate(HR + hr if hr is not None else s["hr"], DIR + directory if directory is not None else s["directory"],
                          day, {"match": match, "unknown": unknown}, list(decisions), strict)


def finding(result, target):
    return next((f for f in result["findings"] if f["target"] == target), None)


def change(result, account):
    return next((c["action"] for c in result["changes"] if c["account"] == account), None)


@pytest.mark.parametrize("match,unknown,wrong,lockout,open_,mixed,stops", [
    ("email", "suspend", 13, 11, 0, 6, 1),
    ("email", "leave", 15, 2, 6, 6, 1),
    ("number", "suspend", 15, 13, 0, 9, 1),
    ("number", "leave", 18, 3, 7, 9, 1),
    ("number_email", "suspend", 10, 8, 0, 2, 1),
    ("number_email", "leave", 13, 3, 7, 2, 1),
])
def test_each_rule_set_goes_wrong_in_its_own_way(match, unknown, wrong, lockout, open_, mixed, stops):
    c = run(match=match, unknown=unknown)["counts"]
    assert (c["wrong"], c["lockout"], c["open"], c["mixed"], c["stops"]) == (wrong, lockout, open_, mixed, stops)


def test_advice_names_what_the_better_rule_fixes_and_what_it_breaks():
    a = run(match="email")["advice"]
    assert (a["match"], a["unknown"], a["wrong"]) == ("number_email", "suspend", 10)
    assert len(a["fixes"]) == 4 and a["adds"] == ["Priya Nair"]


def test_somebody_elses_number_on_an_account_closes_the_wrong_person():
    f = finding(run(), "priya.nair@fernhill.example")
    assert f["cause"] == "wrong_number" and "lockout" in f["harms"]
    assert finding(run(match="email"), "priya.nair@fernhill.example") is None


def test_rehire_is_closed_by_the_older_row_until_decided():
    who = "tomas.brandt@fernhill.example"
    assert finding(run(), who)["cause"] == "two_rows"
    fixed = run(decisions=[{"kind": "link", "target": who, "worker": "E1051"}])
    assert finding(fixed, who) is None and change(fixed, who) == "number"


@pytest.mark.parametrize("match", ["email", "number", "number_email"])
def test_a_link_holds_under_every_rule(match):
    who = "maya.lindqvist@fernhill.example"
    f = finding(run(match=match), who)
    assert f["options"][0]["label"] == "Same person as Maya Okafor (E1022)"
    assert f["cause"] == "unproven" and set(f["harms"]) == {"lockout", "mixed"}
    fixed = run(match=match, decisions=[{"kind": "link", "target": who, "worker": "E1022"}])
    assert finding(fixed, who) is None
    assert not [c for c in fixed["changes"] if c["action"] == "create" and "Okafor" in c["name"]]


def test_new_hire_does_not_inherit_the_mailbox_of_a_namesake():
    f = finding(run(), "new:E1049")
    assert f["cause"] == "address_taken" and f["harms"] == ["mixed"]
    with pytest.raises(InputError, match="already"):
        run(decisions=[{"kind": "address", "target": "new:E1049", "email": "sam.reed@fernhill.example"}])
    fixed = run(decisions=[{"kind": "address", "target": "new:E1049", "email": "sam.reed2@fernhill.example"}])
    assert finding(fixed, "new:E1049") is None and change(fixed, "sam.reed2@fernhill.example") == "create"
    assert change(fixed, "sam.reed@fernhill.example") is None


def test_agency_contractor_needs_an_owner_who_works_here_and_an_end_date():
    d = {"kind": "contractor", "target": "dev.malhotra@fernhill.example", "owner": "E1004", "until": "2027-05-28"}
    assert finding(run(), d["target"])["cause"] == "not_in_hr"
    r = run(decisions=[d])
    assert finding(r, d["target"]) is None and change(r, d["target"]) is None
    assert change(run(decisions=[d], day="2027-05-29", strict=False), d["target"]) == "close"
    assert change(run(decisions=[d], day="2027-05-28", strict=False), d["target"]) is None
    for bad in ({"owner": "E1017"}, {"until": "2026-12-01"}, {"until": ""}, {"until": "2028-12-07"}, {"owner": "E9999"}):
        with pytest.raises(InputError):
            run(decisions=[{**d, **bad}])


def test_hold_leaves_the_account_alone_and_creates_no_second_one():
    who = "maya.lindqvist@fernhill.example"
    r = run(decisions=[{"kind": "hold", "target": who}])
    assert finding(r, who) is None and [h["target"] for h in r["held"]] == [who]
    assert not [c for c in r["changes"] if c["account"].startswith("maya")]


def test_a_leaver_who_runs_something_waits_for_a_handover():
    who = "victor.almeida@fernhill.example"
    assert finding(run(), who)["harms"] == ["stops"]
    r = run(decisions=[{"kind": "handover", "target": who, "owner": "E1001"}])
    assert finding(r, who) is None and change(r, who) == "close"


def test_holding_everything_makes_the_run_ready_with_no_harm_left():
    r = run()
    held = run(decisions=[{"kind": "hold", "target": f["target"]} for f in r["findings"]])
    assert held["counts"]["wrong"] == 0 and len(held["held"]) == 10 and held["ready"]
    assert not r["ready"]
    assert sorted(c["account"].split("@")[0] for c in held["changes"] if c["action"] == "close") == [
        "christopher.doyle", "greg.olsen", "nadia.petrova", "paul.nash"]


def test_two_namesakes_are_never_picked_for_you():
    hr = ("1,Dan,Kim,dan.k@x.example,Active,Employee,2020-01-01,,Sales\n"
          "2,Dan,Kim,dkim@x.example,Terminated,Employee,2021-01-01,2026-01-01,Sales\n")
    f = finding(run(hr, "dan.kim@x.example,Dan,Kim,,active,2026-12-06,2019-01-01,,Sales,\n"), "dan.kim@x.example")
    assert f["cause"] == "two_people"
    assert sorted(o["worker"] for o in f["options"] if o["kind"] == "link") == ["1", "2"]


def test_accents_and_case_do_not_make_a_different_person():
    hr = "7,Zoë,Müller,zoe@x.example,Active,Employee,2020-01-01,,Sales\n"
    r = run(hr, "ZOE@x.example,ZOE,Muller,,active,2026-12-06,2020-01-01,,Sales,\n")
    assert r["counts"]["wrong"] == 0


def test_last_day_still_counts_and_future_starters_are_left_alone():
    hr = ("1,Ann,Bell,ann@x.example,Terminated,Employee,2020-01-01,2026-12-07,Ops\n"
          "2,Bo,Cole,bo@x.example,Active,Employee,2026-12-14,,Ops\n")
    d = ("ann@x.example,Ann,Bell,1,active,2026-12-06,2020-01-01,,Ops,\n"
         "bo@x.example,Bo,Cole,2,active,,2026-12-01,,Ops,\n")
    assert run(hr, d)["changes"] == []
    assert change(run(hr, d, day="2026-12-08"), "ann@x.example") == "close"


def test_second_admin_account_is_seen_as_the_same_person():
    hr = "1,Ann,Bell,ann@x.example,Active,Employee,2020-01-01,,Ops\n"
    d = ("ann@x.example,Ann,Bell,1,active,2026-12-06,2020-01-01,,Ops,\n"
         "adm-ann@x.example,Ann,Bell,,active,2026-12-06,2020-01-01,,Ops,\n")
    f = finding(run(hr, d), "adm-ann@x.example")
    assert f["cause"] == "extra_account" and "link" not in [o["kind"] for o in f["options"]]


def test_missing_sign_in_date_is_asked_about_not_closed_quietly():
    d = "old@x.example,Old,Timer,,active,,2020-01-01,,Ops,\n"
    assert finding(run("1,A,B,a@x.example,Active,Employee,2020-01-01,,Ops\n", d), "old@x.example")["cause"] == "not_in_hr"


@pytest.mark.parametrize("hr,directory,says", [
    ("1,A,B,a@x.example,Paused,Employee,2020-01-01,,Ops\n", None, "line 2"),
    ("1,A,B,a@x.example,Active,Employee,sometime,,Ops\n", None, "line 2"),
    (None, "a@x.example,A,B,,maybe,,,,,\n", "line 2"),
    (None, "a@x.example,A,B,,active,,,,,\nA@x.example,A,B,,active,,,,,\n", "line 3"),
    ("", None, "no rows"),
])
def test_unreadable_rows_are_refused_with_their_line(hr, directory, says):
    with pytest.raises(InputError, match=says):
        run(hr, directory)


def test_other_header_names_and_us_dates_are_read():
    hr = "Worker ID;Preferred First Name;Last Name;Email;Status;Hire Date;Termination Date\n5;Al;Fox;al@x.example;Terminated;1/5/2020;12/1/2026\n"
    d = "username\tfirstname\tlastname\temployeeIdentifier\tstatus\nal@x.example\tAl\tFox\t5\tactivated\n"
    r = check.evaluate(hr, d, DAY, SUSPEND, [])
    assert change(r, "al@x.example") == "close"
    with pytest.raises(InputError, match="Work Email"):
        check.evaluate("Employee ID,First Name,Last Name,Status\n1,a,b,Active\n", d, DAY, SUSPEND, [])


def test_decision_for_an_unknown_account_or_the_wrong_kind_is_refused():
    for d in ({"kind": "hold", "target": "nobody@x.example"}, {"kind": "link", "target": "maya.lindqvist@fernhill.example", "worker": "E0"},
              {"kind": "left", "target": "grace.adeyemi@fernhill.example"}):
        with pytest.raises(InputError):
            run(decisions=[d])


def test_one_employee_number_on_two_people_is_refused():
    hr = ("4,Di,Lee,di@x.example,Active,Employee,2020-01-01,,Ops\n"
          "4,Cy,Ray,cy@x.example,Active,Employee,2020-01-01,,Ops\n")
    with pytest.raises(InputError, match=r"lines 2 and 3.*4"):
        run(hr)


def test_fifteen_hundred_namesakes_do_not_stall_the_check():
    hr = "".join(f"{i},Ann,Lee,n{i}@x.example,Active,Employee,,,\n" for i in range(1500))
    d = "".join(f"a{i}@x.example,Ann,Lee,,active,,,,,\n" for i in range(1500))
    start = time.monotonic()
    r = run(hr, d)
    assert time.monotonic() - start < 3 and {f["cause"] for f in r["findings"]} == {"two_people"}


@pytest.mark.parametrize("second,refused", [
    ("4,Cy,Lee,cy@x.example,Active", True),  # siblings, not one person
    ("4,Di,Ray,ray@x.example,Active", True),  # one person, two active rows that disagree on the address
    ("4,Diana,Lee,di@x.example,Terminated", False),  # longer first name, a rehire
    ("4,Di,Ray,ray@x.example,Terminated", False),
])
def test_rows_sharing_a_number_are_one_person_only_when_the_names_agree(second, refused):
    hr = f"4,Di,Lee,di@x.example,Active,Employee,,,\n{second},Employee,,,\n"
    if refused:
        with pytest.raises(InputError, match="lines 2 and 3"):
            run(hr)
    else:
        run(hr)


def test_two_workers_tied_to_one_suspended_account_are_both_shown():
    hr = ("4,Cy,Moe,cy@x.example,Active,Employee,,,\n"
          "6,Ed,Ray,di@x.example,Active,Employee,,,\n")
    r = run(hr, "di@x.example,Ann,Fox,4,suspended,,,,,\n")
    assert {f["target"] for f in r["findings"]} == {"new:4", "new:6"}
