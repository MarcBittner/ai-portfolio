import itertools
import math
import random

import pytest

from cases import question, read
from swapdesk.engine import Z, bounds, chance, charts_needed, judge, next_case, verdict

Z95 = Z[95]


def test_no_harm_seen_in_600_charts_still_leaves_room_for_some():
    # Score bound with no event: z^2 / (n + z^2) = 2.7055 / 602.7055 = 0.449%.
    low, high = bounds(0, 0, 600, Z95)
    assert high == pytest.approx(2.7055 / 602.7055, abs=1e-6)
    assert low == pytest.approx(-high)


def test_the_bounds_solve_the_score_equation():
    # Tango's score statistic, written out here apart from the engine, must equal z at each bound.
    for b, c, n in [(8, 1, 600), (3, 9, 200), (12, 2, 50), (0, 5, 400)]:
        for d, sign in zip(bounds(b, c, n, Z95), (1, -1), strict=True):
            aa, bb, cc = 2 * n, -b - c + (2 * n - b + c) * d, -c * d * (1 - d)
            q = (math.sqrt(bb * bb - 4 * aa * cc) - bb) / (2 * aa)
            assert (b - c - n * d) / math.sqrt(n * (2 * q + d * (1 - d))) == pytest.approx(sign * Z95, abs=1e-6)


def test_swapping_the_models_mirrors_the_bounds():
    low, high = bounds(7, 2, 300, Z95)
    assert bounds(2, 7, 300, Z95) == (pytest.approx(-high), pytest.approx(-low))


def test_a_harmful_swap_slips_through_in_about_one_case_in_twenty_at_most():
    # True extra harm exactly at the limit of 1%: how often would the desk say switch? Summed exactly, no simulation.
    def pois(k, m):
        return math.exp(-m + k * math.log(m) - math.lgamma(k + 1))

    for n, both in itertools.product((400, 600, 1500), (0.0, 0.002, 0.01)):
        m_new, m_old = n * (0.01 + both), n * both or 1e-12
        wrong = sum(pois(b, m_new) * pois(c, m_old) for b in range(60) for c in range(45) if verdict(b, c, n, 0.01, Z95) == "switch")
        assert wrong < 0.062, (n, both, wrong)


def test_three_verdicts_by_hand():
    # 600 charts, limit 6 in 600 (1%). 1 against 4: net -0.5%. 8 against 1: net +1.17%, standard error sqrt(9)/600 = 0.5%.
    assert verdict(1, 4, 600, 0.01, Z95) == "switch"
    assert verdict(8, 1, 600, 0.01, Z95) == "keep"
    assert verdict(4, 1, 600, 0.01, Z95) == "open"


# --- reading as few charts as possible ---------------------------------------------------


def test_nothing_read_is_not_a_verdict():
    r = judge(question(10, 10), 0.01, Z95)
    assert r.verdict is None
    assert r.unread == 20


def test_no_disagreement_needs_no_reading():
    r = judge(question(), 0.01, Z95)
    assert r.verdict == "switch"


def test_reading_stops_when_the_unread_charts_cannot_change_the_verdict():
    """Against brute force: every way the unread charts could still turn out."""
    rng = random.Random(5)
    stopped = 0
    for _ in range(300):
        q = question(rng.randint(0, 7), rng.randint(0, 5), charts=rng.choice([200, 600, 900]), harmful=rng.choice(["yes", "no"]))
        for c in q.cases:
            c.answer = rng.choice([None, None, "yes", "no", "unclear"])
        loose = [c for c in q.cases if c.answer in (None, "unclear")]
        ends = set()
        for fill in itertools.product(("yes", "no"), repeat=len(loose)):
            answers = {c.id: a for c, a in zip(loose, fill, strict=True)}
            b = sum(1 for c in q.cases if c.candidate == q.harmful and answers.get(c.id, c.answer) != q.harmful)
            o = sum(1 for c in q.cases if c.current == q.harmful and answers.get(c.id, c.answer) != q.harmful)
            ends.add(verdict(b, o, q.charts, 0.01, Z95))
        got = judge(q, 0.01, Z95).verdict
        assert got == (ends.pop() if len(ends) == 1 else None)
        stopped += got is not None and bool(loose)
    assert stopped > 50


def test_a_note_that_does_not_say_can_keep_the_verdict_open():
    q = read(question(9, 1), 0, 0)
    assert judge(q, 0.01, Z95).verdict == "switch"
    for c in q.cases:
        c.answer = "unclear"
    assert judge(q, 0.01, Z95).verdict is None
    assert next_case(q, 0.01, Z95) is None


def test_the_harmful_answer_can_be_yes():
    # "Safe to go home": the harm is a yes for someone who is not.
    q = read(question(8, 1, harmful="yes"), 8, 1)
    r = judge(q, 0.01, Z95)
    assert (r.harm_new, r.harm_old, r.verdict) == (8, 1, "keep")


def test_changing_an_answer_reopens_the_verdict():
    q = read(question(7, 0), 7, 0)
    assert judge(q, 0.01, Z95).verdict == "keep"
    for c in q.cases[:4]:
        c.answer = q.harmful
    assert judge(q, 0.01, Z95).verdict != "keep"


def test_the_order_of_reading_saves_charts():
    """Read in the desk's order and in a shuffled order: the verdict is the same, the desk needs fewer charts."""
    rng = random.Random(11)
    mine = listed = 0
    for _ in range(60):
        q = question(rng.randint(4, 9), rng.randint(4, 9))
        safe = "yes"
        truth = {c.id: safe if rng.random() < (0.5 if c.id[0] == "n" else 0.4) else q.harmful for c in q.cases}
        shuffled = rng.sample(q.cases, len(q.cases))
        ends = []
        for own_order in (True, False):
            for c in q.cases:
                c.answer = None
            n = 0
            while judge(q, 0.01, Z95).verdict is None:
                c = next(c for c in q.cases if c.id == next_case(q, 0.01, Z95)) if own_order else shuffled[n]
                c.answer = truth[c.id]
                n += 1
            ends.append(judge(q, 0.01, Z95).verdict)
            if own_order:
                mine += n
            else:
                listed += n
        assert ends[0] == ends[1]

    assert mine < listed


def test_harm_is_called_shown_only_on_an_exact_test():
    # All misses on one side: 1/8 for three, 1/16 for four, 1/32 for five.
    assert [chance(b, 0) for b in (3, 4, 5)] == [0.125, 0.0625, 0.03125]
    assert chance(8, 1) == pytest.approx(10 / 512)
    assert verdict(4, 0, 300, 0.01, Z95) == "open"
    assert verdict(5, 0, 300, 0.01, Z95) == "keep"


def test_how_many_more_charts():
    # 4 against 1 in 600 is 0.5% net. With the same rates the bound falls under 1% somewhere above 600.
    n = charts_needed(4, 1, 600, 0.01, Z95)
    assert n > 903  # what the plain normal formula gives, which is known to be too short for counts this small
    f = n / 600
    assert bounds(4 * f, 1 * f, n, Z95)[1] <= 0.01 < bounds(4 * (n - 10) / 600, (n - 10) / 600, n - 10, Z95)[1]
    # At twice the limit no number of charts helps.
    assert charts_needed(12, 0, 600, 0.01, Z95) is None
