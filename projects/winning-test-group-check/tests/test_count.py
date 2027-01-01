from groupcheck.count import count_all, score
from groupcheck.shape import GROUPS
from groupcheck.synth import make_test


def test_the_count_comes_out_the_same_when_run_again():
    first, second = count_all(tests=20, null_tests=20), count_all(tests=20, null_tests=20)
    assert first == second


def test_both_halves_and_every_limit_are_counted():
    result = count_all(tests=20, null_tests=10)
    assert sorted(result["limits"]) == ["0.05", "0.10", "0.15"]
    for halves in result["limits"].values():
        for half in (halves["first"], halves["last"]):
            for reading in ("tool", "total_only", "uncorrected"):
                assert sum(sum(v.values()) for v in half[reading].values()) == 10 * len(GROUPS)


def test_a_release_that_reaches_hurt_users_is_counted_as_released():
    for seed in range(200):
        test = make_test(seed)
        hurt = [g for g in GROUPS if test["truth"][g] > 0.10]
        if hurt:
            scored = score(test, 0.10, ["release"] * len(GROUPS))
            assert [answer for truth, answer in scored if truth == "hurt"] == ["release"] * len(hurt)
            return
    raise AssertionError("no hurt test among the seeds")
