import random
from itertools import chain, combinations, product

from noticing.suggest import offers, spend


def test_one_dear_test_can_beat_two_cheap_ones():
    # Mistakes A and B: two tests of 15 minutes, or one of 20 that sees both.
    found = {o.mask: (o.minutes, o.tests) for o in offers([0b01, 0b10, 0b11], [15, 15, 20], 0b11)}
    assert found[0b11] == (20, (2,))
    assert found[0b01] == (15, (0,))


def test_time_goes_where_it_stops_the_most_wrong_reports():
    # Program 1 has a mistake seen 6 times a year for 45 minutes, program 2 has two seen 2 and 3 times for 10 each.
    first, second = offers([1], [45], 1), offers([0b01, 0b10], [10, 10], 0b11)
    assert [o.minutes for o in spend([first, second], [[6], [2, 3]], 45)] == [45, 0]
    assert [o.minutes for o in spend([first, second], [[6], [2, 3]], 40)] == [0, 20]
    assert [o.minutes for o in spend([first, second], [[6], [2, 3]], 65)] == [45, 20]
    assert [o.minutes for o in spend([first, second], [[6], [2, 3]], 0)] == [0, 0]


def test_the_answer_is_the_best_of_all_on_random_cases():
    rng = random.Random(382)
    for _ in range(40):
        programs = []
        for _ in range(2):
            n = rng.randint(1, 5)
            programs.append(([rng.randrange(1, 16) for _ in range(n)], [rng.choice([10, 15, 20, 45]) for _ in range(n)], [rng.randint(1, 6) for _ in range(4)]))
        budget = rng.choice([0, 15, 30, 60, 90])
        picks = spend([offers(m, c, 0b1111) for m, c, _ in programs], [w for *_, w in programs], budget)
        got = sum(w for (_, _, ws), o in zip(programs, picks, strict=True) for i, w in enumerate(ws) if o.mask >> i & 1)
        assert sum(o.minutes for o in picks) <= budget
        subsets = [list(chain.from_iterable(combinations(range(len(m)), r) for r in range(len(m) + 1))) for m, *_ in programs]
        best = 0
        for chosen in product(*subsets):
            if sum(c[i] for (_, c, _), pick in zip(programs, chosen, strict=True) for i in pick) > budget:
                continue
            gain = 0
            for (m, _, ws), pick in zip(programs, chosen, strict=True):
                seen = 0
                for i in pick:
                    seen |= m[i]
                gain += sum(w for i, w in enumerate(ws) if seen >> i & 1)
            best = max(best, gain)
        assert got == best
