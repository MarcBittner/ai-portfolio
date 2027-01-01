"""Each case is small enough to count by hand; the counts are in the comments."""
import pandas as pd
import pytest

from signoff.judge import Policy, SiteSetting, judge

POLICY = Policy(max_disagree_pct=1.0, min_fault_lots=2, min_good_per_chamber=10, max_false_per_100=10.0)
SETTING = {"S": SiteSetting(level=0.5, false_stop_cost=100, missed_wafer_cost=1000)}


def lot(name, day, bad=0, good=10, trained=False, chamber="C1", caught=None, false=0, limits_caught=0, limits_false=0):
    """`caught` faulty wafers score 0.9, the rest 0.1; `false` good wafers score 0.9. Product equals notebook."""
    caught = bad if caught is None else caught
    rows = []
    for i in range(bad + good):
        faulty = i < bad
        hit = i < caught if faulty else i - bad < false
        lim = i < limits_caught if faulty else i - bad < limits_false
        rows.append({"run": f"{name}-{i}", "site": "S", "chamber": chamber, "lot": name,
                     "started": pd.Timestamp("2026-01-01") + pd.Timedelta(days=day, minutes=i),
                     "in_training": trained, "fault": faulty, "notebook_score": 0.9 if hit else 0.1,
                     "product_score": 0.9 if hit else 0.1, "limits_alarm": lim})
    return rows


def run(*lots, setting=None, policy=POLICY, release_level=0.5, change=None):
    rows = pd.DataFrame([r for x in lots for r in x])
    if change:
        change(rows)
    return judge(rows, setting or SETTING, policy, release_level)["sites"][0]


def state(site, key):
    return next(c["state"] for c in site["checks"] if c["key"] == key)


TRAIN = lot("T1", 0, bad=5, trained=True)
GOOD = [lot("E1", 10, bad=4, limits_caught=2), lot("E2", 23, bad=4, caught=3, limits_caught=1, limits_false=2)]


def test_a_site_goes_live_when_every_check_passes():
    s = run(TRAIN, *GOOD)
    assert s["verdict"] == "go_live"
    assert {c["state"] for c in s["checks"]} == {"pass"}
    # 8 faulty wafers: the model misses 1, the limits miss 5. Days 10 to 23 are 14 days, so 2 weeks.
    assert (s["faulty"], s["model"]["missed"], s["limits"]["missed"]) == (8, 1, 5)
    assert s["weeks"] == 2
    # model 1 x 1000 / 2 = 500 a week; limits (5 x 1000 + 2 x 100) / 2 = 2600 a week
    assert (s["model"]["cost_week"], s["limits"]["cost_week"], s["saving_week"]) == (500, 2600, 2100)


def test_wafers_from_a_lot_used_in_training_are_no_evidence():
    shared = lot("E1", 10, bad=4, limits_caught=2)
    shared[0]["in_training"] = True
    s = run(TRAIN, shared, GOOD[1])
    # The whole lot E1 drops out, not only its one trained wafer: one fault lot is left, two are needed.
    assert s["verdict"] == "beside" and s["blocked_by"] == "evidence"
    assert (s["fault_lots"], s["clean_wafers"]) == (1, 14)
    assert state(s, "misses") == "open" and state(s, "cost") == "open"


def test_wafers_run_before_the_last_training_wafer_are_no_evidence():
    s = run(*GOOD, lot("T2", 15, bad=1, trained=True))
    assert s["fault_lots"] == 1


def test_many_faulty_wafers_in_one_lot_count_once():
    s = run(TRAIN, lot("E1", 10, bad=20))
    assert s["faulty"] == 20 and s["fault_lots"] == 1 and s["verdict"] == "beside"


def test_time_to_enough_evidence_follows_the_rate_seen():
    # 1 fault lot in 2 weeks, 1 more needed: 2 weeks
    s = run(TRAIN, lot("E1", 10, bad=3), lot("E2", 23))
    assert s["weeks_to_evidence"] == 2
    assert run(TRAIN, lot("E1", 10))["weeks_to_evidence"] is None


def break_product(rows):
    rows.loc[rows.index[-1], "product_score"] = 0.9


def test_a_product_that_answers_differently_is_held_and_the_wafer_is_named():
    s = run(TRAIN, *GOOD, change=break_product)
    # 1 of 15 + 14 + 14 = 43 wafers differs: 2.3 %
    assert s["verdict"] == "hold" and s["blocked_by"] == "same_answer"
    assert s["disagree"] == 1 and s["wafers"] == 43 and s["disagree_pct"] == pytest.approx(2.33)
    assert s["disagree_runs"][0]["run"] == "E2-13"
    assert s["after_fix"]["verdict"] == "go_live" and s["after_fix"]["saving_week"] == 2100


def test_a_score_difference_that_changes_no_alarm_is_allowed():
    def nudge(rows):
        rows["product_score"] += 0.05
    assert run(TRAIN, *GOOD, change=nudge)["verdict"] == "go_live"


def test_a_missing_product_score_is_a_different_answer():
    def drop(rows):
        rows.loc[rows.index[-1], "product_score"] = None
    assert run(TRAIN, *GOOD, change=drop)["blocked_by"] == "same_answer"


def test_a_model_that_lets_more_faulty_wafers_through_than_the_limits_is_held():
    s = run(TRAIN, lot("E1", 10, bad=4, caught=1, limits_caught=3, limits_false=9), GOOD[1])
    # model misses 3 + 1 = 4, limits miss 1 + 3 = 4: equal passes
    assert state(s, "misses") == "pass"
    s = run(TRAIN, lot("E1", 10, bad=4, caught=0, limits_caught=3, limits_false=9), GOOD[1])
    assert s["verdict"] == "hold" and s["blocked_by"] == "misses"


def test_false_stops_that_cost_more_than_the_faults_hold_the_site():
    lots = [lot("E1", 10, bad=1, good=50, false=5), lot("E2", 23, bad=1, good=50, false=4, limits_caught=1)]
    dear = {"S": SiteSetting(level=0.5, false_stop_cost=200, missed_wafer_cost=1000)}
    # model 9 x 200 / 2 = 900; limits 1 x 1000 / 2 = 500
    s = run(TRAIN, *lots, setting=dear)
    assert (s["verdict"], s["blocked_by"]) == ("hold", "cost")
    # at 100 a stop: 450 against 500
    assert run(TRAIN, *lots)["verdict"] == "go_live"


def test_one_noisy_chamber_is_not_hidden_by_the_site_average():
    quiet = [lot("E1", 10, bad=2, good=80), lot("E2", 23, bad=2, good=80)]
    noisy = lot("E3", 20, good=10, chamber="C2", false=2)
    s = run(TRAIN, *quiet, noisy)
    # 2 of 170 good wafers on the site is 1.2 %, 2 of 10 on C2 is 20 %
    assert (s["verdict"], s["blocked_by"]) == ("beside", "chambers")
    assert [c["name"] for c in s["chambers"] if c["too_noisy"]] == ["C2"]


def test_a_chamber_with_too_few_good_wafers_is_missing_evidence():
    s = run(TRAIN, *GOOD, lot("E3", 20, good=3, chamber="C2"))
    assert s["blocked_by"] == "evidence" and "C2" in s["reason"]


def test_a_chamber_seen_only_in_training_is_missing_evidence():
    s = run(TRAIN, lot("T3", 1, chamber="C3", trained=True), *GOOD)
    assert s["blocked_by"] == "evidence" and "C3" in s["reason"]


def test_a_level_moved_after_seeing_the_evidence_cannot_go_live_on_it():
    moved = {"S": SiteSetting(level=0.4, false_stop_cost=100, missed_wafer_cost=1000)}
    s = run(TRAIN, *GOOD, setting=moved)
    assert (s["verdict"], s["blocked_by"]) == ("beside", "level")


def test_work_is_ordered_by_money_waiting_and_names_who_acts():
    rows = pd.DataFrame([r for x in (TRAIN, *GOOD) for r in x])
    other = rows.assign(site="Z", run="z" + rows["run"])
    both = pd.concat([rows, other], ignore_index=True)
    break_product(both)
    cheap = {"S": SiteSetting(0.4, 100, 1000), "Z": SiteSetting(0.5, 100, 3000)}
    out = judge(both, cheap, POLICY, 0.5)
    assert [(w["site"], w["who"]) for w in out["work"]] == [("Z", "Software engineer"), ("S", "Field engineer")]


def test_no_clean_wafer_gives_no_number_instead_of_a_zero():
    s = run(TRAIN)
    assert s["verdict"] == "beside" and s["model"] is None and s["saving_week"] is None
    assert s["who"] == "Data scientist"


def test_a_wafer_nobody_labelled_proves_nothing_but_still_counts_for_same_answer():
    def unlabel(rows):
        rows["fault"] = rows["fault"].astype(object)
        rows.loc[rows["lot"] == "E1", "fault"] = None
    s = run(TRAIN, *GOOD, change=unlabel)
    assert (s["wafers"], s["clean_wafers"], s["fault_lots"]) == (43, 14, 1)
