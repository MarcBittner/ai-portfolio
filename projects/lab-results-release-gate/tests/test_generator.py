from collections import Counter

from labgate import generator


def test_sixty_deliveries_of_six_tests_with_a_ledger():
    past = generator.past_deliveries()
    assert len(past) == 60
    assert sum(len(d.ledger) for d in past) == 360


def test_both_halves_hold_every_kind():
    past = generator.past_deliveries()
    first, second = (Counter(k for d in half for k in d.ledger.values()) for half in (past[:30], past[30:]))
    assert first == second
    assert set(first) == set(generator.KIND_NAMES)


def test_the_same_seed_makes_the_same_deliveries():
    assert generator.past_deliveries() == generator.past_deliveries()
