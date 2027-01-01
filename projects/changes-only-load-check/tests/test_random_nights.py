from changeload import random_nights


def test_200_random_nights_give_equal_numbers_both_ways():
    assert random_nights.check(200) == {"nights": 200, "equal": 200}


def test_the_random_nights_contain_the_hard_cases():
    kinds = set()
    for seed in range(200):
        _, changes = random_nights.random_night(seed)
        seqs = [c["change_seq"] for c in changes]
        kinds |= {"repeat"} if len(seqs) != len(set(seqs)) else set()
        kinds |= {"out of order"} if seqs != sorted(seqs) else set()
        kinds |= {c["op"] for c in changes}
    assert kinds == {"repeat", "out of order", "insert", "update", "delete"}
