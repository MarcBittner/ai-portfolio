import pytest

from hrsync import check, run, sample
from hrsync.parse import InputError

DAY = "2026-12-07"
RULES = {"match": "number_email", "unknown": "suspend"}


@pytest.fixture
def held():
    s = sample.load()
    r = check.evaluate(s["hr"], s["directory"], DAY, RULES, [])
    return {"hr": s["hr"], "directory": s["directory"], "day": DAY, "rules": RULES,
            "decisions": [{"kind": "hold", "target": f["target"]} for f in r["findings"]]}


def state(csv_text, account):
    return next(line for line in csv_text.splitlines() if line.startswith(account)).split(",")[4]


def test_run_is_refused_while_somebody_would_be_locked_out(held):
    with pytest.raises(InputError, match="10"):
        run.first(**{**held, "decisions": []})


def test_run_closes_leavers_first_and_reads_every_change_back(held):
    r = run.first(**held)
    assert r["status"] == "done"
    kinds = [s["action"] for s in r["steps"]]
    assert kinds[:4] == ["close"] * 4 and "close" not in kinds[4:]
    assert r["steps"][0]["account"].startswith("nadia.petrova")
    assert all(s["status"] == "done" and s["read_back"] for s in r["steps"])
    assert state(r["directory"], "greg.olsen") == "suspended"
    again = check.evaluate(held["hr"], r["directory"], DAY, RULES, held["decisions"])
    assert again["changes"] == []


def test_lost_answer_is_looked_up_not_sent_again(held):
    r = run.first(**held, stop_after=3)
    assert r["status"] == "stopped"
    n = len(r["steps"])
    assert [s["status"] for s in r["steps"]] == ["done"] * 3 + ["unknown"] + ["waiting"] * (n - 4)
    sent = r["sent"]
    again = run.resume(r["directory"], r["steps"], DAY)
    assert again["status"] == "done"
    assert again["steps"][3]["status"] == "found"
    assert again["sent"] == n - 4 and sent == 4
    assert again["directory"] == run.first(**held)["directory"]


def test_lost_answer_on_a_new_account_makes_no_second_one(held):
    n = len(run.first(**held)["steps"])
    r = run.first(**held, stop_after=n - 1)
    assert r["steps"][-1]["action"] == "create" and r["steps"][-1]["status"] == "unknown"
    again = run.resume(r["directory"], r["steps"], DAY)
    assert again["directory"].count("noor.rahman@") == 1 and again["sent"] == 0


def test_scim_directory_refuses_a_second_user_with_the_same_address():
    d = run.Directory(sample.load()["directory"])
    code, body = d.call("POST", "/Users", {"userName": "Hana.Suzuki@fernhill.example", "active": True})
    assert code == 409 and body["scimType"] == "uniqueness"
    assert d.call("GET", "/Users/nope")[0] == 404


@pytest.fixture
def night(held):
    r = run.first(**held)
    return {**held, "day": "2026-12-08", "directory": r["directory"], "yesterday": held["hr"]}


def go(night, kind, brake=3, mode="check"):
    hr = run.tomorrow(night["yesterday"], night["directory"], night["day"], kind)
    return run.night(**{**night, "hr": hr}, brake=brake, mode=mode)


def test_normal_night_closes_two_leavers(night):
    r = go(night, "normal")
    assert r["status"] == "done" and [c["reason"] for c in r["closures"]] == ["left", "left"]


def test_brake_set_too_low_stops_a_normal_night(night):
    assert go(night, "normal", brake=1)["status"] == "stopped"


def test_short_file_changes_nothing_and_names_what_the_missing_share(night):
    r = go(night, "short")
    assert r["status"] == "stopped" and r["directory"] == night["directory"] and r["steps"] == []
    assert sum(c["reason"] == "missing" for c in r["closures"]) == 8
    assert sum(c["reason"] == "left" for c in r["closures"]) == 1
    assert "Support" in r["shared"]


def test_only_people_marked_as_left_are_closed_when_asked(night):
    r = go(night, "short", mode="left_only")
    assert r["status"] == "done" and len([s for s in r["steps"] if s["action"] == "close"]) == 1
    assert state(r["directory"], "hana.suzuki") == "active"


def test_loose_brake_locks_a_department_out_and_undo_reopens_only_them(night):
    r = go(night, "short", brake=20)
    assert r["status"] == "done" and state(r["directory"], "hana.suzuki") == "suspended"
    left = next(c["account"] for c in r["closures"] if c["reason"] == "left")
    u = run.undo(r["directory"], [c["account"] for c in r["closures"] if c["reason"] == "missing"])
    assert state(u["directory"], "hana.suzuki") == "active" and state(u["directory"], left) == "suspended"
    assert len(u["steps"]) == 8


def test_leaving_unknown_accounts_open_hides_a_leaver_whose_row_vanished(night):
    r = go({**night, "rules": {**RULES, "unknown": "leave"}}, "short")
    assert r["status"] == "done" and len(r["closures"]) == 1 and r["missing_left_open"] == 8


def test_brake_hint_comes_from_the_busiest_day_in_hr():
    s = sample.load()
    assert check.evaluate(s["hr"], s["directory"], DAY, RULES, [])["busiest_day"] == 1


def test_new_hire_with_a_new_address_survives_the_next_night(held):
    fixed = [d for d in held["decisions"] if d["target"] != "new:E1049"]
    fixed.append({"kind": "address", "target": "new:E1049", "email": "sam.reed2@fernhill.example"})
    case = {**held, "rules": {"match": "email", "unknown": "suspend"}}
    todo = check.evaluate(case["hr"], case["directory"], DAY, case["rules"], fixed)["findings"]
    case["decisions"] = fixed + [{"kind": "hold", "target": f["target"]} for f in todo]
    r = run.first(**case)
    assert state(r["directory"], "sam.reed2@") == "active"
    n = run.night(**{**case, "directory": r["directory"], "day": "2026-12-08"}, yesterday=case["hr"], brake=3)
    assert n["closures"] == [] and n["steps"] == []


@pytest.mark.parametrize("match", ["email", "number", "number_email"])
def test_new_account_is_not_closed_the_next_night_by_an_old_row(match):
    hr = ("Employee ID,First Name,Last Name,Work Email,Worker Status,Start Date,Last Day\n"
          "8,Ida,Moe,ida@x.example,Active,2026-12-01,\n8,Ida,Moe,ida@x.example,Terminated,2020-01-01,2024-01-01\n")
    d = "Email,First Name,Last Name,State\nal@x.example,Al,Fox,suspended\n"
    rules = {"match": match, "unknown": "suspend"}
    f = check.evaluate(hr, d, DAY, rules, [])["findings"]
    assert [(x["target"], x["cause"]) for x in f] == [("new:8", "two_rows")]
    decisions = [{"kind": f[0]["options"][0]["kind"], "target": "new:8"}]
    r = run.first(hr, d, DAY, rules, decisions)
    n = run.night(hr, r["directory"], "2026-12-08", rules, decisions, hr, 3)
    assert state(r["directory"], "ida@") == "active" and n["steps"] == []


def test_a_contractor_whose_account_is_suspended_can_be_reopened():
    d = ("Email,First Name,Last Name,Employee ID,State\nold@x.example,Bo,Ray,,suspended\n")
    hr = "Employee ID,First Name,Last Name,Work Email,Worker Status\n1,Ann,Lee,ann@x.example,Active\n"
    c = check.evaluate(hr, d, DAY, RULES, [{"kind": "contractor", "target": "old@x.example", "owner": "1", "until": "2027-01-01"}])
    assert next(x for x in c["changes"] if x["action"] == "reopen")["why"].startswith("on the contractor list")


def test_number_is_not_written_when_an_old_row_would_use_it_to_close_the_account():
    hr = ("Employee ID,First Name,Last Name,Work Email,Worker Status,Start Date,Last Day\n"
          "2,Ann,Lee,ann@x.example,Active,2026-01-01,\n2,Ann,Lee,,Terminated,2020-01-01,2024-01-01\n")
    d = "Email,First Name,Last Name,State\nann@x.example,Ann,Lee,active\n"
    r = run.first(hr, d, DAY, RULES, [])
    assert run.night(hr, r["directory"], "2026-12-08", RULES, [], hr, 3)["closures"] == []


TWO = ("Employee ID,First Name,Last Name,Work Email,Worker Status,Start Date,Last Day\n"
       "2,Ann,Lee,ann@x.example,Active,2026-01-01,\n3,Bo,Ray,bo@x.example,Active,2026-01-01,\n")
TWO_ACCOUNTS = ("Email,First Name,Last Name,Employee ID,State,Last Sign-in,Used By\n"
                "ann@x.example,Ann,Lee,2,active,2026-12-06,\nbo@x.example,Bo,Ray,3,active,2026-12-06,Payroll job\n")


@pytest.mark.parametrize("mode", run.MODES)
def test_night_leaves_a_rehired_person_alone_when_the_old_row_would_close_the_account(mode):
    hr = TWO + "2,Ann,Lee,ann@x.example,Terminated,2020-01-01,2024-01-01\n"
    n = run.night(hr, TWO_ACCOUNTS, "2026-12-08", RULES, [], TWO, 3, mode)
    assert state(n["directory"], "ann@") == "active" and n["closures"] == []
    assert [(x["name"], x["held"]) for x in n["asks"]] == [("Ann Lee", True)]


def test_night_names_a_new_hire_who_gets_no_account():
    hr = TWO + "4,Ann,Leeds,ann@x.example,Active,2026-12-08,\n"
    n = run.night(hr, TWO_ACCOUNTS, "2026-12-08", {"match": "number", "unknown": "suspend"}, [], TWO, 3)
    assert ("Ann Leeds", True) in [(x["name"], x["held"]) for x in n["asks"]]
    assert state(n["directory"], "ann@") == "active"


def test_night_closes_a_leaver_and_names_what_stops_with_the_account():
    hr = TWO.replace("bo@x.example,Active,2026-01-01,", "bo@x.example,Terminated,2026-01-01,2026-12-07")
    n = run.night(hr, TWO_ACCOUNTS, "2026-12-08", RULES, [], TWO, 3)
    assert state(n["directory"], "bo@") == "suspended"
    assert [(x["name"], x["held"]) for x in n["asks"]] == [("Bo Ray", False)] and "Payroll job" in n["asks"][0]["why"]


def test_sample_nights_leave_nothing_to_ask(night):
    assert go(night, "normal")["asks"] == [] and go(night, "short")["asks"] == []


@pytest.mark.parametrize("gone", ["3,Bo,Ray,bo@x.example,Terminated,2026-01-01,2026-12-07\n", ""])
@pytest.mark.parametrize("decision", [{"kind": "service"}, {"kind": "contractor", "until": "2027-03-01"}])
def test_kept_account_stays_open_when_its_owner_leaves(gone, decision):
    accounts = TWO_ACCOUNTS + "rooms@x.example,Rooms,,,active,2026-12-07,\n"
    kept = [decision | {"target": "rooms@x.example", "owner": "3"}]
    hr = "".join(TWO.splitlines(True)[:2]) + gone
    n = run.night(hr, accounts, "2026-12-08", RULES, kept, TWO, 3)
    assert state(n["directory"], "rooms@") == "active" and state(n["directory"], "bo@") == "suspended"
    assert "another owner" in next(x["why"] for x in n["asks"] if x["name"] == "Rooms")
