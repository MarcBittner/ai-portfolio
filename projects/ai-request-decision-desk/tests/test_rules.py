"""Expected values were worked out by hand from the inputs written here."""
import pytest

from decisiondesk.models import LogRow, Pilot, Portfolio, Request
from decisiondesk.rules import judge_pilot, judge_request, num, plan


def ask(**kw):
    base = {"id": "r", "title": "Letters", "department": "Clinical", "volume": 200, "minutes_now": 30, "minutes_ai": 6,
                "minutes_check": 9, "redo_share": 0.1, "minutes_redo": 10, "build_hours": 40, "run_hours": 5,
                "data": "none", "tool": "approved", "goes_outside": False, "fixed_rule": False, "decides_alone": False}
    return Request(**{**base, **kw})


def rows(before, drafts, checks, redo=0, slips_before=0, slips_ai=0, exposed=0):
    out = [LogRow(when="before", draft=m, check=0, redo=0, slipped=i < slips_before) for i, m in enumerate(before)]
    out += [LogRow(when="with_ai", draft=d, check=c, redo=redo, slipped=i < slips_ai, exposed=i < exposed)
            for i, (d, c) in enumerate(zip(drafts, checks, strict=True))]
    return out


def pilot(log, **kw):
    base = {"id": "p", "title": "Answers", "department": "RFPs", "volume": 100, "bar_minutes": 8, "support_hours": 40,
                "rollout_hours": 20, "goes_outside": True, "log": log}
    return Pilot(**{**base, **kw})


def test_net_hours_counts_checking_redo_and_upkeep():
    # 30 - (6 + 9 + 0.1*10) = 14 min; 200*14/60 = 46.67 h; less 5 h upkeep = 41.67
    v = judge_request(ask())
    assert v.advice == "go"
    assert v.net_minutes == 14
    assert v.claimed_hours == 80          # 200 * (30 - 6) / 60: what the asker sees
    assert v.net_hours == pytest.approx(41.67, abs=0.01)


def test_checking_that_eats_the_saving_is_a_no_and_says_what_would_change_it():
    # 8 - (2 + 5 + 0.2*5) = 0 min, less 3 h upkeep
    v = judge_request(ask(volume=300, minutes_now=8, minutes_ai=2, minutes_check=5, redo_share=0.2,
                          minutes_redo=5, run_hours=3, build_hours=30))
    assert v.advice == "no_saving"
    assert v.net_hours == -3
    # payback in 6 months needs 30/6 + 3 = 8 h a month = 1.6 min an item, so checking must be 5 - 1.6 = 3.4
    assert v.bar_minutes == 1.6
    assert v.check_must_be == 3.4


def test_no_checking_time_would_save_it():
    v = judge_request(ask(minutes_now=8, minutes_ai=9))
    assert v.advice == "no_saving" and v.check_must_be is None


def test_slow_payback_is_a_no():
    # net 25 min * 4 / 60 = 1.67 h a month; 50 h of build takes 30 months
    v = judge_request(ask(volume=4, minutes_now=90, minutes_ai=20, minutes_check=40, redo_share=0.25,
                          minutes_redo=20, run_hours=0, build_hours=50))
    assert v.advice == "too_small"
    assert v.payback_months == 30


def test_written_rule_means_no_ai_even_when_the_saving_is_large():
    assert judge_request(ask(fixed_rule=True)).advice == "not_ai"


def test_patient_data_in_a_general_tool_stops_it_before_the_sum_and_the_fix_clears_it():
    v = judge_request(ask(data="phi", tool="general"))
    assert v.advice == "change_first"
    assert "general" in v.reason
    assert judge_request(ask(data="phi", tool="approved")).advice == "go"
    assert judge_request(ask(data="confidential", tool="general")).advice == "change_first"


def test_outside_work_needs_a_check_and_a_person_decides():
    assert judge_request(ask(goes_outside=True, minutes_check=0)).advice == "change_first"
    assert judge_request(ask(decides_alone=True)).advice == "change_first"


def test_the_data_rule_comes_before_the_fixed_rule():
    assert judge_request(ask(data="phi", tool="general", fixed_rule=True)).advice == "change_first"


def test_missing_facts_are_asked_for_not_guessed():
    v = judge_request(ask(volume=None, minutes_check=None))
    assert v.advice == "ask"
    assert [q.field for q in v.questions] == ["volume", "minutes_check"]
    assert v.net_hours is None


def test_unknown_data_is_a_question_too():
    assert judge_request(ask(data=None)).advice == "ask"


def test_committees():
    assert judge_request(ask()).committees == ["IT Steering Committee"]
    both = ["IT Steering Committee", "AI Governance Committee"]
    for kw in ({"data": "phi"}, {"data": "confidential"}, {"goes_outside": True}):
        assert judge_request(ask(**kw)).committees == both


def test_pilot_stops_when_even_the_best_reading_is_under_the_bar():
    # before 52, with AI 17 + 24 + 8 = 49: saves 3 with no spread, bar is 8
    v = judge_pilot(pilot(rows([52] * 20, [17] * 20, [24] * 20, redo=8)))
    assert (v.advice, v.saving, v.claimed_minutes) == ("stop", 3, 35)


def test_pilot_scales_only_when_the_worst_reading_clears_the_bar():
    before, draft = [29, 31] * 10, [9, 11] * 10
    # mean saving 30 - 10 - 5 = 15. Each group: variance 20/19, so se = sqrt(2*(20/19)/20) = 0.3244;
    # t for 19 degrees, 90% = 1.729, so 15 +- 0.561
    v = judge_pilot(pilot(rows(before, draft, [5] * 20)))
    assert v.advice == "scale"
    assert (v.low, v.high) == (pytest.approx(14.44, abs=0.01), pytest.approx(15.56, abs=0.01))
    assert judge_pilot(pilot(rows(before, draft, [5] * 20), bar_minutes=15)).advice == "adjust"


def test_faster_but_more_errors_got_out_is_not_ready_to_scale():
    log = rows([30] * 20, [10] * 20, [5] * 20, slips_before=1, slips_ai=2)
    assert judge_pilot(pilot(log)).advice == "adjust"


def test_error_share_is_compared_not_the_count():
    # 1 of 20 before is 5%, 2 of 40 with AI is 5%: not worse
    log = rows([30] * 20, [10] * 40, [5] * 40, slips_before=1, slips_ai=2)
    assert judge_pilot(pilot(log)).advice == "scale"


def test_too_few_items_is_no_verdict():
    v = judge_pilot(pilot(rows([30] * 20, [10] * 9, [5] * 9)))
    assert v.advice == "measure"
    assert "11 more" in v.reason
    assert judge_pilot(pilot([])).advice == "measure"


def test_exposed_member_data_stops_a_pilot_whatever_it_saves():
    assert judge_pilot(pilot(rows([30] * 20, [10] * 20, [5] * 20, exposed=1))).advice == "stop_report"
    assert judge_pilot(pilot(rows([], [10], [5], exposed=1))).advice == "stop_report"


def small(id_, minutes_now, build, **kw):
    # 60 a month, nothing but drafting and one minute of checking: net hours = minutes_now - 1
    return ask(id=id_, volume=60, minutes_now=minutes_now, minutes_ai=0, minutes_check=1, redo_share=0,
               minutes_redo=0, run_hours=0, build_hours=build, **kw)


def test_best_set_beats_best_first():
    # 100 h free. A: 31 h/month for 60 h (12*31-60=312). B and C: 21 h/month for 50 h (202 each, 404 together).
    p = plan(Portfolio(hours=100, items=[small("A", 32, 60), small("B", 22, 50), small("C", 22, 50)]))
    assert {i for i, r in p.items.items() if r.call == "go"} == {"B", "C"}
    assert p.items["A"].call == "later"
    assert (p.used, p.free, p.net_hours) == (100, 0, 42)


def test_running_pilots_hold_hours_and_stopping_one_lets_work_in():
    dead = pilot(rows([52] * 20, [17] * 20, [24] * 20, redo=8), support_hours=40)
    items = [dead, small("A", 32, 60)]
    p = plan(Portfolio(hours=60, items=items))
    assert p.items["A"].call == "go" and p.freed == 40
    kept = plan(Portfolio(hours=60, items=[dead.model_copy(update={"keep": True}), items[1]]))
    assert kept.items["A"].call == "later"
    assert kept.items["p"].call == "kept"
    assert kept.override_cost == 31 and kept.override_loses == ["A"]


def test_sponsor_focus_changes_the_order():
    a, b = small("A", 32, 60), small("B", 28, 60, department="HR")
    assert plan(Portfolio(hours=60, items=[a, b])).items["A"].call == "go"
    # HR counts half as much again: 27*1.5 = 40.5 beats 31
    assert plan(Portfolio(hours=60, items=[a, b], focus="HR")).items["B"].call == "go"


def test_loudest_first_uses_the_same_hours_and_the_true_saving():
    loud = ask(id="L", chased=9, volume=300, minutes_now=8, minutes_ai=2, minutes_check=5, redo_share=0.2,
               minutes_redo=5, run_hours=3, build_hours=30)
    p = plan(Portfolio(hours=60, items=[small("A", 32, 60, chased=1), loud]))
    assert p.loudest.ids == ["L"] and p.loudest.net_hours == -3
    assert p.net_hours == 31


def test_loudest_first_names_the_data_it_would_expose():
    p = plan(Portfolio(hours=60, items=[ask(id="B", chased=5, data="phi", tool="general")]))
    assert p.loudest.exposes == ["B"]
    assert p.loudest.net_hours == 0


def test_forced_request_takes_hours_but_never_past_the_data_rule():
    weak = ask(id="W", volume=300, minutes_now=8, minutes_ai=2, minutes_check=5, redo_share=0.2,
               minutes_redo=5, run_hours=3, build_hours=30, force=True)
    p = plan(Portfolio(hours=60, items=[small("A", 32, 60), weak]))
    assert p.items["W"].call == "forced" and p.items["A"].call == "later"
    assert p.override_cost == 34            # 31 without it, -3 with it
    blocked = plan(Portfolio(hours=60, items=[ask(id="W", data="phi", tool="general", force=True)]))
    assert blocked.items["W"].call == "change_first"


def test_overcommitted_team_is_said_not_hidden():
    p = plan(Portfolio(hours=30, items=[small("A", 32, 60, force=True), small("B", 22, 10)]))
    assert p.free == -30
    assert p.items["B"].call == "later"


def test_empty_portfolio():
    p = plan(Portfolio(hours=160, items=[]))
    assert p.free == 160 and p.net_hours == 0


def test_figures_round_the_way_the_page_rounds_them():
    # the page uses Math.round(x * 10) / 10; the same figure must not read 5 in one place and 5.1 in another
    assert (num(5.05), num(0.25), num(-3), num(-3.05), num(4)) == ("5.1", "0.3", "-3", "-3", "4")
