"""Every expected value here was worked out by hand from the written rule, not copied from a run."""
from datetime import date, timedelta

import pytest

from signoffdesk import engine
from signoffdesk.models import Row, Settings

MONDAY = date(2027, 3, 1)


def row(n, lead, second, group="Alpha", stage="design", status="done", ago=None, **kw):
    ago = ago if ago is not None else (0 if status == "due" else 40 - n % 40)
    return Row(work_id=f"T-{n}", date=MONDAY - timedelta(days=ago), group=group, stage=stage, title=f"Piece {n}",
               status=status, lead_flags=lead, second_flags=second, **kw)


def reads(*pairs, start=1, **kw):
    return [row(start + i, a, b, **kw) for i, (a, b) in enumerate(pairs)]


def cell(rows, **settings):
    s = Settings(**settings)
    return engine.cells(rows, s)["Alpha"]["design"]


CLEAN = ([], [])
CAUGHT = (["tested"], ["tested"])
MISSED = ([], ["tested"])
MINOR_MISS = ([], ["verb"])


def test_four_reads_with_two_flaws_caught_hand_over_the_sign_off():
    assert cell(reads(CLEAN, CAUGHT, CLEAN, CAUGHT)).state == "solo"


def test_one_critical_miss_in_the_last_four_holds_whatever_the_average_says():
    c = cell(reads(*[CAUGHT] * 9, MISSED))
    assert c.catch_rate == 0.9
    assert c.state == "hold" and c.missed == {"tested": 1}


def test_a_hold_ends_when_four_reads_in_a_row_have_no_critical_miss():
    rows = reads(CAUGHT, CAUGHT, CAUGHT, CAUGHT, MISSED, CLEAN, CLEAN, CAUGHT)
    c = cell(rows)
    assert c.state == "hold" and c.next_step.startswith("1 more read")
    c = cell(rows + [row(9, *CLEAN)])
    assert c.state == "solo" and (c.flaws, c.caught) == (6, 5)


def test_a_lead_who_never_met_a_flaw_is_unproven_not_ready():
    c = cell(reads(CLEAN, CLEAN, CLEAN, CLEAN, CLEAN))
    assert c.state == "unproven" and "flaw" in c.reason


def test_too_few_reads_is_unproven():
    c = cell(reads(CAUGHT, CAUGHT, CLEAN))
    assert c.state == "unproven" and c.reads == 3


def test_low_catch_rate_on_minor_points_is_paired():
    c = cell(reads(CAUGHT, CAUGHT, CAUGHT, MINOR_MISS))
    assert c.catch_rate == 0.75 and c.state == "paired"
    assert "1 more flaw" in c.next_step
    assert cell(reads(CAUGHT, CAUGHT, CAUGHT, MINOR_MISS), catch_bar=0.75).state == "solo"


def test_a_lead_who_returns_everything_does_not_win():
    alarm = (["verb"], [])
    c = cell(reads(CAUGHT, CAUGHT, alarm, alarm))
    assert c.catch_rate == 1.0 and c.confirm_rate == 0.5
    assert c.state == "paired" and "sound work" in c.reason


def test_the_standard_can_be_changed_and_the_decision_follows():
    rows = reads(*[CAUGHT] * 4, MINOR_MISS)
    assert cell(rows).state == "solo"
    assert cell(rows, critical=["tested", "verb"]).state == "hold"


def test_reads_older_than_eight_weeks_do_not_count():
    old = [row(i, *CAUGHT, ago=57) for i in range(1, 5)]
    assert cell(old + [row(9, *CLEAN, status="due")]).reads == 1
    edge = [row(i, *CAUGHT, ago=56) for i in range(1, 5)]
    assert cell(edge + [row(9, *CLEAN, status="due")]).reads == 5


def test_practice_pieces_prove_skill_but_never_replace_real_reads_or_cause_a_hold():
    real = reads(CLEAN, CLEAN, CLEAN, CLEAN)
    done = [row(20, ["tested", "source"], ["tested", "source"], status="practice")]
    assert cell(real + done).state == "solo"
    assert cell(real[:3] + done).state == "unproven"
    c = cell(real + [row(20, ["source"], ["source", "tested"], status="practice")])
    assert c.state == "paired" and c.catch_rate == 0.5


def test_speed_counts_rework_after_sign_off():
    rows = [row(1, *CLEAN, baseline_days=10, signoff_days=4, rework_days=5),
            row(2, *CLEAN, baseline_days=10, signoff_days=6, rework_days=1)]
    s = engine.speed(rows)
    assert (s.at_signoff, s.after_rework) == (50, 20)
    assert engine.speed([row(3, *CLEAN)]) is None


# The plan. Design reads take 45 minutes, analysis 40, development and evaluation 30.

def due(n, count, group, stage="design"):
    return [row(n + i, [], None, group=group, stage=stage, status="due") for i in range(count)]


def solo(group, stage, start):
    return reads(CAUGHT, CAUGHT, CLEAN, CLEAN, group=group, stage=stage, start=start)


def test_held_work_is_read_in_full_and_what_does_not_fit_waits():
    rows = reads(CAUGHT, CAUGHT, CAUGHT, MISSED) + due(50, 4, "Alpha")
    p = engine.board(rows, Settings(hours=3, coaching_hours=1)).plan
    assert len(p.reads) == 2 and len(p.waiting) == 2      # 120 min budget, 45 each
    assert p.waiting_minutes == 90
    assert [c.group for c in p.coaching] == ["Alpha"]
    assert p.waiting_without_coaching == 0                # 180 min budget takes all four
    assert "Alpha" in p.stop[0] and "design" in p.stop[0].lower()


def test_a_released_lead_reads_paired_work_for_others_and_only_at_that_stage():
    paired = reads(CAUGHT, CAUGHT, CAUGHT, MINOR_MISS)
    base = paired + due(50, 3, "Alpha")                   # half of three, rounded up: 2 reads
    p = engine.board(base + solo("Beta", "design", 70), Settings()).plan
    assert len(p.peer_reads) == 2 and {r.reader for r in p.peer_reads} == {"Beta"} and not p.reads
    p = engine.board(base + solo("Beta", "analysis", 70), Settings()).plan
    assert not p.peer_reads and len(p.reads) == 2
    p = engine.board(base + solo("Beta", "design", 70), Settings(peer_hours=1)).plan
    assert len(p.peer_reads) == 1 and len(p.reads) == 1   # 60 min holds one 45-minute read


def test_held_work_is_never_passed_to_a_peer():
    rows = reads(CAUGHT, CAUGHT, CAUGHT, MISSED) + due(50, 1, "Alpha") + solo("Beta", "design", 70)
    p = engine.board(rows, Settings()).plan
    assert not p.peer_reads and len(p.reads) == 1


def test_early_stages_are_read_first():
    rows = due(50, 1, "Alpha", "evaluation") + due(60, 1, "Alpha", "analysis")
    p = engine.board(rows, Settings(hours=1, coaching_hours=0)).plan
    assert [r.stage for r in p.reads] == ["analysis"] and [r.stage for r in p.waiting] == ["evaluation"]


def test_coaching_goes_where_it_gives_back_most_time():
    a = reads(CAUGHT, MISSED, CAUGHT, CAUGHT) + due(50, 1, "Alpha")
    b = reads(CAUGHT, MISSED, CAUGHT, CAUGHT, group="Beta", start=20) + due(60, 3, "Beta")
    p = engine.board(a + b, Settings(hours=4, coaching_hours=1)).plan
    assert [c.group for c in p.coaching] == ["Beta"]
    assert p.coaching[0].minutes_back == 135 and p.coaching[0].focus == "tested"


def test_recording_a_read_turns_a_solo_stage_into_a_hold_and_uses_the_hours():
    rows = solo("Alpha", "design", 1) + due(50, 3, "Alpha")
    before = engine.board(rows, Settings())
    after_rows, outcome = engine.record(rows, "T-50", ["tested"], Settings())
    after = engine.board(after_rows, Settings())
    assert before.cells["Alpha"]["design"].state == "solo"
    assert after.cells["Alpha"]["design"].state == "hold"
    assert outcome.missed == ["tested"] and outcome.critical_missed == ["tested"]
    assert after.plan.used_minutes == 45 and len(after.plan.reads) == 2
    assert any("Alpha" in c for c in engine.changes(before, after))
    assert rows[4].second_flags is None                   # the input is not modified


def test_recording_is_refused_twice_or_before_the_lead_has_read():
    rows = due(50, 1, "Alpha") + [row(51, None, None, status="due")]
    once, _ = engine.record(rows, "T-50", [], Settings())
    with pytest.raises(engine.Refused, match="already"):
        engine.record(once, "T-50", [], Settings())
    with pytest.raises(engine.Refused, match="lead has not"):
        engine.record(rows, "T-51", [], Settings())
    with pytest.raises(engine.Refused, match="No piece"):
        engine.record(rows, "nope", [], Settings())
