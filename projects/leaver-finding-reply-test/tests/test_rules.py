from replytest import build, damage, engine
from replytest.situations import account, person


def run(facts, reply="A"):
    return engine.run(build.files(facts), reply)


def one(last_day="2026-10-22", **kw):
    return {"people": [person(last_day, accounts=[account()], **kw)]}


def names(result):
    return [p["name"] for p in result["people"]]


def test_the_two_made_up_people_are_found_and_the_rating_is_high():
    result = engine.run(engine.sample(), "A")
    assert sorted(names(result)) == ["Owen Tadesse", "Petra Lindqvist"]
    assert result["rating"] == "High"
    said = {p["name"]: p["use"]["state"] for p in result["people"]}
    assert said == {"Petra Lindqvist": "proven", "Owen Tadesse": "cannot"}


def test_approval_that_held_all_period_lowers_to_medium_and_no_further():
    result = engine.run(engine.sample(), "B")
    assert result["rating"] == "Medium"
    assert result["rating_without"] == "High"
    assert result["alone_before_usd"] == 25000 and result["alone_after_usd"] == 2000


def test_closing_today_does_not_move_the_rating_or_close_the_finding():
    result = engine.run(engine.sample(), "C")
    assert result["rating"] == "High" and result["finding_open"]
    assert "Not yet proven fixed" in result["decision"]


def test_change_a_record_and_the_ending_changes():
    files = engine.sample()
    files["approval_setting.csv"] = files["approval_setting.csv"].replace(
        "2026-07-01,,on,", "2026-07-01,2026-11-02,on,2000,day_total\n2026-11-03,2026-11-08,off,2000,day_total\n2026-11-09,,on,")
    files = damage.recount(files, "approval_setting.csv")
    assert engine.run(files, "B")["rating"] == "High"


def test_came_back_with_a_new_number_is_not_a_finding():
    facts = {"people": [person("2026-08-14", accounts=[account(closed="2026-08-14T17:00")], came_back="2026-10-01")]}
    assert run(facts)["rating"] == "No finding"


def test_employee_turned_contractor_keeps_access():
    facts = one("2026-09-30", moved_to_contractor="2026-10-01")
    assert run(facts)["rating"] == "No finding"


def test_friday_leaver_has_until_monday():
    on_time = {"people": [person("2026-10-16", accounts=[account(closed="2026-10-19T23:00")])]}
    late = {"people": [person("2026-10-16", accounts=[account(closed="2026-10-20T08:00")])]}
    assert run(on_time)["rating"] == "No finding"
    assert run(late)["rating"] == "High"


def test_holiday_moves_the_deadline():
    facts = {"people": [person("2026-11-25", accounts=[account(closed="2026-11-27T10:00")])]}
    assert run(facts)["rating"] == "No finding"


def test_closed_and_opened_again_a_week_later_is_found():
    facts = {"people": [person("2026-09-01", accounts=[account(closed="2026-09-01T17:00",
                                                                reopened="2026-09-09T09:00")])]}
    assert run(facts)["rating"] == "High"


def test_shared_password_goes_to_a_person():
    facts = one()
    facts["people"][0]["accounts"] = [account(closed="2026-10-22T17:00")]
    facts["shared"] = True
    result = run(facts)
    assert result["rating"] == "Cannot say" and result["for_a_person"]


def test_mail_program_sign_in_is_not_a_person_using_the_account():
    result = run(one(mail_sign_in="2026-10-27T07:00"))
    assert result["people"][0]["use"]["state"] == "proven"
    used = run(one(person_sign_in="2026-10-27T07:00"))
    assert used["people"][0]["use"]["state"] == "used"


def test_payout_entered_before_the_last_day_and_sent_after_is_not_use():
    result = run(one(payout=("2026-10-22T17:50", "2026-10-23T09:00")))
    assert result["people"][0]["use"]["state"] == "proven"


def test_second_account_of_the_sender_as_approver_defeats_the_control():
    assert run({**one(), "approval": "self_approved"}, "B")["rating"] == "High"


def test_payout_of_exactly_the_limit_needs_no_approval():
    assert run({**one(), "extra_payout": 2000}, "B")["rating"] == "Medium"
    assert run({**one(), "extra_payout": 2001}, "B")["rating"] == "High"


def test_many_small_payouts_reach_the_daily_total():
    assert run({**one(), "many_small": True}, "B")["rating"] == "High"
    assert run({**one(), "approval": "each"}, "B")["rating"] == "High"


def test_two_small_gaps_together_send_money():
    pair = {"people": [person("2026-09-10", accounts=[account(send=False, enter=True)]),
                       person("2026-09-17", accounts=[account(send=False, approve=True)])]}
    assert run(pair)["rating"] == "High"
    alone = {"people": pair["people"][:1]}
    assert run(alone)["rating"] == "Medium"


def test_reply_true_for_one_and_false_for_the_other_is_said_for_each():
    files = engine.sample()
    files["accounts_today.csv"] = "\n".join(
        line.replace("closed,2027-01-04T08:10:00", "open,") for line in files["accounts_today.csv"].splitlines()) + "\n"
    said = {p["name"]: p["closed_today"]["state"] for p in engine.run(files, "C")["people"]}
    assert said == {"Petra Lindqvist": "true", "Owen Tadesse": "false"}


def test_damaged_lists_never_give_the_all_clear():
    for name, files in damage.all_sets():
        for reply in "ABC":
            assert engine.run(files, reply)["rating"] not in ("No finding", "Low"), (name, reply)


def test_a_cut_list_is_cannot_say_not_fine():
    facts = {"people": [person("2026-10-22", accounts=[account(closed="2026-10-22T17:00")])], "damage": "round_rows"}
    result = run(facts)
    assert result["rating"] == "Cannot say" and result["problems"]
