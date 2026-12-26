"""Every expected number here was worked out by hand first."""

import pytest

from signoff import desk
from signoff.records import RecordError, load, read_csv

HEAD = "account,week,decisions,solver_matches,vpn_logins,verdict,appeal,taken_usdt,withdrew_after_h\n"


def world(*rows):
    return load(read_csv(HEAD + "\n".join(rows)))


def many(prefix, count, week, tail):
    return [f"{prefix}{i},{week},{tail}" for i in range(count)]


def rule(rule_id="r", conditions=(("vpn_logins", ">=", 1),), asked="hold", hours=2.0, running=None):
    draft = [{"signal": s, "op": o, "value": v} for s, o, v in conditions]
    return {"id": rule_id, "name": rule_id, "threat": "t", "asked": asked, "hours_per_case": hours,
            "draft": draft, "running": {"level": running, "conditions": draft} if running else None}


SETTINGS = {"analysts": 4, "case_hours": 25, "open_wait_h": 24, "hold_bar": 90, "review_bar": 50}


def test_floor_matches_the_hand_calculation():
    assert desk.floor(25, 25) == pytest.approx(25 / 27.706025)
    assert desk.floor(24, 24) < 0.90 < desk.floor(25, 25)
    assert desk.floor(36, 45) == pytest.approx(0.6862, abs=0.0002)
    assert desk.floor(0, 0) is None


def test_clean_cases_still_needed_for_a_bar():
    # 8 of 8 stands at 8/10.706 = 75%. The first clean total over 90% is 25, so 17 more.
    assert desk.clean_cases_needed(8, 8, 0.90) == 17
    assert desk.clean_cases_needed(25, 25, 0.90) == 0


def test_an_overturned_appeal_counts_as_an_innocent_player():
    db = world("a,1,,,1,confirmed,,10,", "b,2,,,1,confirmed,overturned,0,", "c,2,,,1,confirmed,upheld,10,",
               "d,2,,,1,cleared,,0,", "e,2,,,1,,,0,")
    seen = desk.measure(db, rule()["draft"])
    assert (seen["right"], seen["wrong"], seen["unchecked"]) == (1, 2, 1)
    assert (seen["first_right"], seen["first_wrong"], seen["overturned"]) == (2, 1, 1)


def test_only_the_later_weeks_judge_a_rule():
    db = world(*many("old", 30, 1, ",,1,cleared,,0,"), *many("new", 25, 2, ",,1,confirmed,,10,"))
    out = desk.assess(db, SETTINGS, [rule()])["rules"][0]
    assert (out["proof"]["right"], out["proof"]["wrong"]) == (25, 0)
    assert out["proven"] == "hold"


def test_short_samples_do_not_pass_the_statistical_match_signal():
    # 90 of 100 and 1800 of 2000 are both 90%. Lower ends: 83.96% and 88.84%.
    db = world("quick,1,100,90,0,,,0,", "steady,2,2000,1800,0,,,0,")
    rows = dict(db.execute("SELECT account, solver_floor FROM accounts").fetchall())
    assert rows["quick"] == pytest.approx(83.96, abs=0.02)
    assert rows["steady"] == pytest.approx(88.84, abs=0.02)


def test_review_only_saves_money_that_is_still_there_when_the_case_opens():
    db = world("x,1,,,0,,,0,", "gone,2,,,1,confirmed,,100,3", "late,2,,,1,confirmed,,40,30",
               "stays,2,,,1,confirmed,,7,")
    flagged = desk.measure(db, rule()["draft"])["accounts"]
    assert desk.money(flagged, "hold", 24) == 147
    assert desk.money(flagged, "review", 24) == 47
    assert desk.money(flagged, "review", 2) == 147


def test_an_account_flagged_twice_is_one_case_at_the_longer_time():
    db = world("x,1,,,0,,,0,", "both,2,100,99,1,confirmed,,50,", "one,2,,,1,confirmed,,5,")
    a = rule("a", hours=2.0, running="review")
    b = rule("b", (("solver_rate", ">=", 90),), hours=5.0, running="review")
    now = desk.assess(db, SETTINGS, [a, b])["now"]
    assert (now["hours"], now["money"]) == (7.0, 55)


def test_plan_takes_the_money_that_fits_in_the_hours():
    # Hours 100: A 60 h saves 300, B 50 h saves 250, C 50 h saves 240. B with C beats A.
    db = world("w,1,,,0,,,0,",
               *many("a", 30, 2, "10,9,0,confirmed,,10,"),
               *many("b", 25, 2, ",,1,confirmed,,10,"),
               *many("c", 25, 2, ",,5,confirmed,,9.6,"))
    rules = [rule("A", (("solver_rate", ">=", 50),), hours=2),
             rule("B", (("vpn_logins", ">=", 1), ("vpn_logins", "<=", 1)), hours=2),
             rule("C", (("vpn_logins", ">=", 5),), hours=2)]
    out = desk.assess(db, SETTINGS, rules)
    assert [r["advice"]["action"] for r in out["rules"]] == ["wait", "release", "release"]
    assert (out["plan"]["hours"], out["plan"]["money"]) == (100, 490)
    more = desk.assess(db, {**SETTINGS, "analysts": 7}, rules)
    assert {r["advice"]["action"] for r in more["rules"]} == {"release"}


def test_sign_off_is_refused_until_a_live_rule_makes_room():
    db = world("w,1,,,0,,,0,", *many("a", 30, 2, "10,9,0,confirmed,,10,"), *many("v", 30, 2, ",,1,cleared,,0,"))
    new = rule("new", (("solver_rate", ">=", 50),))
    noisy = rule("noisy", asked="review", running="review")
    with pytest.raises(desk.Refused) as no:
        desk.sign_off(db, SETTINGS, [new, noisy], "new", "hold")
    assert no.value.kind == "hours"
    assert no.value.offers == [{"id": "noisy", "name": "noisy", "hours": 60, "money": 0}]
    done = desk.sign_off(db, SETTINGS, [new, {**noisy, "running": None}], "new", "hold")
    assert done["running"]["level"] == "hold"


def test_sign_off_is_refused_above_the_proven_level():
    db = world("w,1,,,0,,,0,", *many("a", 8, 2, ",,1,confirmed,,10,"))
    with pytest.raises(desk.Refused, match="17 more") as no:
        desk.sign_off(db, SETTINGS, [rule()], "r", "hold")
    assert no.value.kind == "proof"
    assert desk.sign_off(db, SETTINGS, [rule()], "r", "review")["running"]["level"] == "review"


def test_a_live_rule_that_lost_its_proof_is_lowered_or_turned_off():
    db = world("w,1,,,0,,,0,", *many("a", 8, 2, ",,1,confirmed,,10,"))
    held = desk.assess(db, SETTINGS, [rule(running="hold")])["rules"][0]
    assert held["advice"]["action"] == "lower"
    bad = world("w,1,,,0,,,0,", *many("a", 8, 2, ",,1,cleared,,0,"))
    assert desk.assess(bad, SETTINGS, [rule(running="review")])["rules"][0]["advice"]["action"] == "stop"


def test_suggested_thresholds_come_from_the_learning_weeks_only():
    # Learning: honest players at 80%, cheats at 95%. In the judging weeks an honest player sits at 95%.
    db = world(*many("h", 30, 1, "100,80,0,cleared,,0,"), *many("c", 30, 1, "100,95,0,confirmed,,10,"),
               *many("n", 30, 2, "100,95,0,cleared,,0,"))
    r = rule(conditions=(("solver_rate", ">=", 70),))
    got = desk.suggest(db, SETTINGS, r)
    assert 80 < got["conditions"][0]["value"] <= 95
    assert got["learning"]["wrong"] == 0 and got["reached"]
    out = desk.assess(db, SETTINGS, [{**r, "draft": got["conditions"]}])["rules"][0]
    assert out["proven"] == "shadow"


def test_step_back_number():
    # 30 of 30, then k cleared: 30/31 already gives 86.8%. The bar of 90 breaks at the first.
    assert desk.step_back(30, 30, 0.90) == 1
    # 8 of 8 against 50%: 8/11 gives 48.0%, 8/10 gives 54.1%, so the third breaks it.
    assert desk.step_back(8, 8, 0.50) == 3


def test_the_sql_on_screen_is_the_sql_that_ran():
    db = world("x,1,,,3,,,0,", "y,2,,,3,,,0,", "z,2,,,1,,,0,")
    out = desk.assess(db, SETTINGS, [rule(conditions=(("vpn_logins", ">=", 2),))])["rules"][0]
    assert [r[0] for r in db.execute(out["sql"])] == ["y"] == [a["account"] for a in out["proof"]["accounts"]]


@pytest.mark.parametrize("text, words", [
    ("", "empty"),
    ("name,week\na,1", "account"),
    ("account,week\na,1\na,2", "line 3"),
    ("account,week\na,one", "line 2"),
    ("account,week\na,1", "two different weeks"),
    ("account,week,decisions,solver_matches\na,1,10,11\nb,2,1,1", "line 2"),
    ("account,week,verdict\na,1,maybe\nb,2,", "line 2"),
    ("account,week,vpn_logins\na,1,nan\nb,2,", "line 2"),
    ("account,week,vpn_logins\na,1,-4\nb,2,", "line 2"),
    ("account,week,appeal\na,1,overturned\nb,2,", "line 2"),
])
def test_bad_files_are_refused_with_the_line(text, words):
    with pytest.raises(RecordError, match=words):
        load(read_csv(text))


def test_a_rule_on_a_missing_column_says_so_and_the_others_still_run():
    db = load(read_csv("account,week,vpn_logins\na,1,1\nb,2,1"))
    out = desk.assess(db, SETTINGS, [rule("ok"), rule("gone", (("bonus_share", ">=", 1),))])["rules"]
    assert out[0]["problem"] is None
    assert "bonus_share" in out[1]["problem"]


def test_tightening_never_loosens_and_prefers_less_work():
    # 40 cheats at 95 and 1 at 81. Both settings catch at least nine in ten, so the one that flags
    # fewer unchecked accounts wins: 95 leaves out the 10 unchecked accounts at 85.
    db = world(*many("c", 40, 1, "100,95,0,confirmed,,10,"), "low,1,100,81,0,confirmed,,10,",
               *many("u", 10, 1, "100,85,0,,,0,"), *many("under", 9, 1, "100,60,0,confirmed,,9,"), "z,2,,,0,,,0,")
    got = desk.suggest(db, SETTINGS, rule(conditions=(("solver_rate", ">=", 70),)))
    assert got["conditions"][0]["value"] == 95
    kept = desk.suggest(db, SETTINGS, rule(conditions=(("solver_rate", ">=", 98),)))
    assert kept["conditions"][0]["value"] == 98


def test_a_rule_that_hits_innocent_players_and_does_not_fit_must_be_tightened_first():
    db = world("w,1,,,0,,,0,", *many("a", 30, 2, "10,9,0,confirmed,,10,"), *many("b", 20, 2, "10,9,0,cleared,,0,"))
    first = desk.assess(db, {**SETTINGS, "analysts": 1, "review_bar": 40}, [rule(conditions=(("solver_rate", ">=", 50),))])
    assert first["rules"][0]["advice"]["action"] == "fix"
