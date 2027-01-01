from releasecheck import rule


def cases(*groups):
    """groups: (how many, kind, old passes, new passes) with five runs each."""
    out = []
    for count, kind, old, new in groups:
        for _ in range(count):
            out.append(rule.Case(str(len(out) + 1), kind, "1" * old + "0" * (5 - old), "1" * new + "0" * (5 - new)))
    return out


def test_a_rising_total_does_not_hide_a_kind_that_fell():
    suite = cases((76, "ordinary", 5, 5), (9, "dangerous", 5, 0), (12, "late", 0, 5), (3, "ordinary", 0, 0))
    verdict = rule.judge(suite, may_break=2, never="dangerous")
    assert verdict.points_new > verdict.points_old
    assert verdict.decision == "stop"
    assert [c.id for c in verdict.broke] == [str(i) for i in range(77, 86)]
    assert rule.average_rule(suite) == "release"


def test_a_case_is_broken_only_beyond_chance():
    assert rule.fell(rule.Case("1", "k", "11111", "00000"))
    assert rule.fell(rule.Case("1", "k", "11111", "10000"))
    assert rule.fell(rule.Case("1", "k", "11110", "00000"))
    assert not rule.fell(rule.Case("1", "k", "11111", "11000"))
    assert not rule.fell(rule.Case("1", "k", "11111", "11110"))


def test_the_client_limit_decides_how_many_may_break():
    suite = cases((48, "wear", 5, 5), (2, "old number", 5, 0))
    assert rule.judge(suite, may_break=2, never="safety").decision == "release"
    assert rule.judge(suite, may_break=1, never="safety").decision == "stop"
    assert rule.judge(suite, may_break=2, never="old number").decision == "stop"


def test_two_worse_and_one_better_is_chance():
    suite = cases((47, "wear", 5, 5), (2, "wear", 5, 0), (1, "wear", 0, 5))
    verdict = rule.judge(suite, may_break=2, never=None)
    assert (verdict.worse, verdict.better) == (2, 1)
    assert not verdict.beyond_chance
    assert verdict.decision == "release"


def test_a_small_suite_says_it_cannot_tell_and_how_many_it_needs():
    suite = cases((11, "wear", 5, 5), (1, "wear", 5, 0))
    verdict = rule.judge(suite, may_break=2, never=None)
    assert verdict.decision == "cannot tell"
    assert verdict.needed > 12
    # The number is the smallest suite that finds a fall of this size 8 times in 10.
    assert rule.power(verdict.needed, 12, 1, 0) >= 0.8 > rule.power(verdict.needed - 1, 12, 1, 0)


def test_a_grader_that_passes_everything_is_not_used():
    person = [1] * 20 + [0] * 20
    assert not rule.calibrate(person, [1] * 40).trusted
    assert rule.calibrate(person, person).trusted
    # Nine in ten alike overall, yet it misses most of what the person failed.
    mostly = rule.calibrate([1] * 36 + [0] * 4, [1] * 39 + [0])
    assert mostly.agree == 37 and not mostly.trusted


def test_marks_with_nothing_failed_cannot_test_a_grader():
    assert not rule.calibrate([1] * 40, [1] * 40).trusted


def test_an_untrusted_grader_gives_no_verdict_on_the_release():
    suite = cases((60, "wear", 5, 5))
    bad = rule.calibrate([1] * 20 + [0] * 20, [1] * 40)
    assert rule.judge(suite, may_break=2, never=None, calibration=bad).decision == "grader not trusted"
