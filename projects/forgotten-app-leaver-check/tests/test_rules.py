import json
import sys
from datetime import UTC, date, datetime
from functools import cache
from pathlib import Path

import pytest

from leavercheck import apps, check, evidence, files, timing

ROOT = Path(__file__).resolve().parent.parent
ANSWERS = json.loads((ROOT / "tools/answers_a.json").read_text())


@cache
def firm():
    return files.load(files.DATA)


@cache
def run(level=3):
    return check.run(firm(), level)


def who(name, level=3):
    return next(p for p in run(level)["people"] if p["name"] == name)


def finding(name, app, level=3):
    return next(f for f in who(name, level)["findings"] if f["app"] == app)


def utc(text):
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def test_there_are_fourteen_leavers_and_the_groups_add_up():
    for level in (1, 2, 3):
        result = run(level)
        assert len(result["people"]) == 14
        assert sum(result["counts"].values()) == 14


def test_each_choice_names_the_apps_it_covers():
    assert [(len(run(n)["checked"]), len(run(n)["not_checked"])) for n in (1, 2, 3)] == [(12, 0), (17, 1), (23, 3)]
    assert "in the 12 apps we checked" in run(1)["sentence"].lower()
    assert "with 3 more not checked" in run(3)["sentence"]
    assert "none still has access" in run(1)["sentence"]


def test_new_last_name_is_found_by_the_former_address():
    assert finding("Maren Oduya", "Design Board")["matched_by"] == "former work address"


def test_private_address_held_by_hr_finds_the_person():
    assert finding("Marcus Hale", "Sketchwire")["matched_by"] == "address HR holds"


def test_two_people_with_one_name_go_to_a_person_with_both_shown():
    found = finding("Arjun Mehta", "Signflow")
    assert found["result"] == "ask"
    assert {c["office"] for c in found["candidates"]} == {"Pune", "Denver"}
    assert who("Arjun Mehta")["group"] == "ask"


def test_contractor_who_came_back_as_employee_is_not_a_leaver():
    assert "Lena Ortiz" not in [p["name"] for p in run()["people"]]


def test_someone_who_left_twice_counts_once_with_the_later_day():
    assert [p["last_day"] for p in run()["people"] if p["name"] == "Marcus Hale"] == ["2026-12-11"]


def test_shared_mailbox_is_no_person():
    for person in run()["people"]:
        assert all(f["account"] != "events@example.com" for f in person["findings"])
    assert who("Marcus Hale")["group"] == "ok"


def test_address_handed_on_goes_to_a_person():
    found = finding("Vikram Nair", "Seat Planner")
    assert found["result"] == "ask"
    assert {c["name"] for c in found["candidates"]} == {"Vikram Nair", "Nisha Menon"}


def test_hr_told_it_late():
    person = who("Rohan Iyer", 1)
    assert person["group"] == "late"
    assert person["cause"] == "HR told IT 3 days after the last day."


def test_ticked_step_that_the_app_never_confirmed():
    assert who("Dana Whitford", 1)["cause"] == "The step was ticked and the app never confirmed."


def test_scim_record_change_is_no_proof_of_the_closing_time():
    assert finding("Dana Whitford", "Helpharbor")["result"] == "time not proven"


def test_1140_pm_in_pune_is_in_time_and_1220_am_is_late():
    assert who("Ananya Rao", 1)["group"] == "ok"
    assert who("Vikram Nair", 1)["group"] == "late"
    assert timing.judge(utc("2026-11-13T18:10:00"), date(2026, 11, 13), "Pune")["result"] == "same day"
    late = timing.judge(utc("2026-11-13T18:50:00"), date(2026, 11, 13), "Pune")
    assert late["result"] == "late" and late["hours"] == pytest.approx(1 / 3, abs=0.01)
    # Friday 12:20 AM in Pune is still Friday in Denver.
    assert timing.judge(utc("2026-11-13T18:50:00"), date(2026, 11, 13), "Denver")["result"] == "same day"


def test_the_week_the_clocks_change():
    closed = utc("2026-11-02T06:30:00")
    denver = timing.judge(closed, date(2026, 11, 1), "Denver")
    assert denver["result"] == "same day" and denver["local"] == "2026-11-01 23:30"
    calgary = timing.judge(closed, date(2026, 11, 1), "Calgary")
    assert calgary["result"] == "late" and calgary["local"] == "2026-11-02 00:30"
    assert timing.judge(closed, date(2026, 11, 1), "Pune")["local"] == "2026-11-02 12:00"
    assert who("Cole Brannigan")["group"] == "ok"


def test_closed_before_the_last_day_is_its_own_fault():
    assert who("Sofia Lindqvist")["group"] == "early"


def test_suspended_in_google_but_open_in_an_app_with_its_own_password():
    assert finding("Jonah Pratt", "Google Workspace")["result"] == "same day"
    assert finding("Jonah Pratt", "Slotpick")["result"] == "open"
    assert who("Jonah Pratt", 1)["group"] == "ok"
    assert who("Jonah Pratt", 2)["group"] == "open"


def test_open_account_that_runs_a_job_is_handed_over_first():
    card = run()["card"]
    assert card["name"] == "Maren Oduya" and card["app"] == "Design Board"
    assert card["next_step"].startswith("Hand over the Friday asset export first, then close")
    assert "Monday, January 4, 2027" in card["next_step"]
    assert card["how_found"].startswith("Finance pays for this app. It is not behind the company sign-in")
    assert card["days_open"] == 45


def test_a_yearly_charge_is_missed_by_a_look_at_one_quarter():
    assert "Chartdeck" in apps.app_list(firm(), 3, months=12)
    assert "Chartdeck" not in apps.app_list(firm(), 3, months=3)
    assert apps.monthly_price(firm(), "Chartdeck")["yearly"] is True


def test_card_names_are_joined_and_unclear_charges_are_not_binned():
    assert apps.name_charge("DSGNBRD* TEAM 4415") == "Design Board"
    assert apps.name_charge("NORTHGATE RESELL*VLTLG BKP") == "Vaultling"
    assert [c["description"] for c in run()["ask_finance"]] == ["PAYPRO *83821 SUBSCR"]
    assert len(run()["not_software"]) == 3


def test_a_free_app_shows_only_in_the_google_log():
    assert "Pollsnap" not in apps.app_list(firm(), 1)
    assert "Pollsnap" in apps.app_list(firm(), 2)


def test_lists_that_cannot_be_trusted_are_not_checked():
    reasons = {n["app"]: n["reason"] for n in run()["not_checked"]}
    assert reasons["Testlab"] == "the list stops at 100 rows, the app says it has 131 users"
    assert reasons["Transcribly"] == "nobody has sent a user list yet"
    assert reasons["Uplight"].startswith("the list is from November 18, 2026")


def test_a_missing_list_never_lowers_the_number_without_an_answer(tmp_path):
    broken = files.load(files.DATA)
    del broken.lists["Vaultling"]
    after = check.run(broken, 3)
    assert len(after["not_checked"]) == len(run()["not_checked"]) + 1
    assert "with 4 more not checked" in after["sentence"]


def test_each_added_source_keeps_every_finding_of_the_one_before():
    def found(level):
        return {(p["name"], f["app"], f["account"], f["result"])
                for p in run(level)["people"] for f in p["findings"]}

    assert found(1) <= found(2) <= found(3)


def test_open_seats_are_added_from_the_statement():
    money = run()["money"]
    assert money["monthly"] == pytest.approx(sum(line["monthly"] for line in money["lines"]))
    assert {line["app"] for line in money["lines"]} == {"Design Board", "Slotpick"}
    assert money["monthly"] == pytest.approx(27.0)
    assert run(1)["money"]["monthly"] == 0


def test_same_input_gives_the_same_file():
    first = evidence.to_csv(firm(), run())
    again = evidence.to_csv(files.load(files.DATA), check.run(files.load(files.DATA), 3))
    assert first == again
    assert "no account found" in first and "not checked" in first


def test_cells_that_a_spreadsheet_would_run_are_made_harmless():
    for text in ("=1+1", "+1", "-1", "@x"):
        assert evidence.safe(text) == "'" + text


def test_the_leavers_accounts_in_the_answers_are_all_named_or_asked():
    result = run()
    named = {(f["app"], f["row"]): f["result"] for p in result["people"] for f in p["findings"]}
    skipped = {n["app"] for n in result["not_checked"]}
    for answer in ANSWERS["leaver_accounts"]:
        key = (answer["app"], answer["row"])
        if answer["app"] in skipped:
            continue
        if answer["truth"] == "leaver":
            assert named.get(key) == answer["result"], answer
        else:
            assert key not in named, answer


def test_no_code_of_the_app_reads_the_right_answers():
    for path in (ROOT / "src").rglob("*.py"):
        assert "answers" not in path.read_text(), path


def test_the_figures_on_the_page_are_the_ones_a_fresh_count_gives():
    sys.path.insert(0, str(ROOT / "tools"))
    import score

    assert json.loads(score.OUT.read_text()) == score.score()


def test_the_named_person_still_works_here_and_is_called_what_they_are():
    gone = {p["name"] for p in run()["people"]}
    for level in (1, 2, 3):
        assert all(entry["owner"] not in gone for entry in apps.app_list(firm(), level).values())
    assert "who first opened it with Google" in finding("Jonah Pratt", "Slotpick", 2)["next_step"]
    assert "whose card pays for it" in run()["card"]["next_step"]

    broken = files.load(files.DATA)
    for user in broken.google_users:
        if user["primaryEmail"] == "jonah.pratt@example.com":
            broken.token_events.insert(0, {"time": min(e["time"] for e in broken.token_events),
                                           "email": user["primaryEmail"], "app_name": "PollSnap"})
    assert apps.app_list(broken, 2)["Pollsnap"]["owner"] != "Jonah Pratt"
