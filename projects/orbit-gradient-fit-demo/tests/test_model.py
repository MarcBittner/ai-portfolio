import math

from orbitfit import checks, fit, model


def test_fit_recovers_the_hidden_parameters_within_their_uncertainty():
    out = fit.fit(orbits=3, noise_km=0.1, seed=1)
    assert out["misfit"] < 1.5 < out["history"][0]["misfit"]
    for p in out["parameters"]:
        assert p["off_in_sigmas"] < 3, p
        assert p["sigma"] > 0


def test_more_noise_means_more_uncertainty():
    a = fit.fit(noise_km=0.05)["parameters"]
    b = fit.fit(noise_km=0.5)["parameters"]
    assert all(y["sigma"] > 3 * x["sigma"] for x, y in zip(a, b, strict=True))


def test_automatic_gradients_match_central_differences():
    assert all(r["passes"] for r in checks.gradient_check(60, "rk4")["rows"])


def test_hard_shadow_gives_no_gradient_and_soft_edge_does():
    hard, soft = checks.shadow_gradient(50, 360)["rows"]
    assert hard["gradient"] == 0 and not hard["usable"]
    assert soft["usable"], soft


def test_edge_narrower_than_the_sample_spacing_is_not_usable():
    assert not checks.shadow_gradient(5, 90)["rows"][1]["usable"]


def test_euler_at_a_long_step_is_refused_and_rk4_at_30_s_passes():
    rows = {(r["method"], r["dt"]): r for r in checks.step_table()["rows"]}
    assert not rows[("euler", 300.0)]["usable"]
    assert rows[("rk4", 30.0)]["usable"]


def test_orbit_without_forces_on_it_but_gravity_returns_to_its_start():
    x, y = model.simulate((0, 0, 0, 0), [fit.PERIOD], 10.0)[0]
    assert math.dist((x, y), (model.R0, 0)) < 0.01
