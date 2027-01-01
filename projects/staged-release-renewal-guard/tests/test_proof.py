from releaseguard.proof import run


def test_no_harm_is_almost_never_stopped_and_a_real_fall_is_caught():
    healthy = run(releases=150, fall=0.0, seed=1)
    harmed = run(releases=60, fall=0.08, seed=2)
    assert healthy["stopped"] <= 0.03
    assert healthy["naive_stopped"] > 3 * max(healthy["stopped"], 0.03)
    assert harmed["stopped"] >= 0.8


def test_a_fall_as_large_as_the_accepted_one_rarely_goes_to_everyone():
    assert run(releases=150, fall=0.03, seed=3)["went"] <= 0.06
