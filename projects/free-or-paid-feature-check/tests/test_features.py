from freeorpaid import features, runner

FIVE = {"The five changes the tool promises": ["columns", "kinds", "counts", "doubles"]}


def test_ten_features_and_the_rule_decides_each_side():
    assert len(features.FEATURES) == 10
    for f in features.FEATURES:
        assert f.side == ("free" if f.cares == "the person who does the work" else "paid") or f.disputed
        assert features.answer(f.id)["rule"] == features.RULE[f.side]


def test_the_two_disputed_cases_show_both_arguments_and_stay_free():
    disputed = [f for f in features.FEATURES if f.disputed]
    assert [f.id for f in disputed] == ["teamrules", "history"]
    for f in disputed:
        a = features.answer(f.id)
        assert a["side"] == "free" and a["for_free"] and a["for_paid"]


def test_moving_a_free_feature_to_paid_stops_the_users_who_need_it():
    users = features.users_after("doubles")
    stopped = [u["role"] for u in users if u["stopped_by_move"]]
    assert stopped == ["Bookkeeper who checks supplier files"]
    assert len(users) == 5
    assert "Find doubled rows" in features.still_paid("doubles")


def test_moving_a_paid_feature_to_free_stops_nobody():
    assert not any(u["stopped_by_move"] for u in features.users_after("report"))
    assert len(features.still_paid("report")) == 2


def test_the_full_sample_run_finds_every_kind_of_change():
    out = "\n".join(runner.full().findings)
    for part in ('renamed to "customer_id"', "Either", "now holds text", "Rows:", "empty cells", "copies of an earlier"):
        assert part in out


def test_without_doubles_the_tool_runs_and_loses_that_finding():
    r = runner.move("doubles")
    assert r["removed"] == ["lastgood/doubles.py"]
    assert not r["whole"]
    assert len(r["lost"]) == 1 and "copies" in r["lost"][0]


def test_without_a_command_line_nothing_runs():
    r = runner.move("local")
    assert not r["whole"] and "nothing runs on your computer" in r["runs"][-1]["output"]


def test_without_team_rules_the_file_changes_are_all_still_reported():
    r = runner.move("teamrules")
    assert r["whole"] and len(r["lost"]) == 1 and r["lost"][0].startswith("Team rule broken")


def test_without_history_the_command_is_gone():
    r = runner.move("history")
    assert r["whole"] and not r["lost"]
    assert r["runs"][-1]["status"] == 2 and "invalid choice" in r["runs"][-1]["output"]


def test_every_move_runs_without_a_crash():
    for f in features.FEATURES:
        r = runner.move(f.id)
        assert not any("Traceback" in x["output"] for x in r["runs"]), (f.id, r["runs"])


def test_approval_moved_to_free_has_no_verified_name():
    out = runner.move("approvals")["runs"][-1]["output"]
    assert "not verified" in out


def test_sign_in_moved_to_free_checks_a_real_signature():
    out = runner.move("signin")["runs"][-1]["output"]
    assert "Signed in as analyst@example.org" in out
