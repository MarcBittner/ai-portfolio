import pytest

jax = pytest.importorskip("jax")

from orbitfit import fit, jax_model, model  # noqa: E402


def test_dual_numbers_and_jax_give_the_same_position_and_jacobian():
    seconds = fit.PERIOD
    theta = jax.numpy.array(fit.TRUTH)
    position = jax_model.final_position(theta, seconds, 60.0)
    jac = jax.jacfwd(jax_model.final_position)(theta, seconds, 60.0)
    values, rows = model.jacobian(fit.TRUTH, [seconds], 60.0)
    for i in range(2):
        assert float(position[i]) == pytest.approx(values[i], rel=1e-10, abs=1e-8)
        for j in range(4):
            assert float(jac[i][j]) == pytest.approx(rows[i][j], rel=1e-7, abs=1e-9)
