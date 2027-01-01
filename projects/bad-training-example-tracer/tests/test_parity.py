"""PyTorch and JAX run the same network: same outputs and same gradients, in 64-bit floats."""

from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
np = pytest.importorskip("numpy")
jax = pytest.importorskip("jax")

from tracer_train import data, jaxnet, model, train

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"


@pytest.fixture(scope="module")
def both():
    jax.config.update("jax_enable_x64", True)
    base = {k: v.double() for k, v in train.load(ARTIFACTS / "base-1.safetensors").items()}
    lora = {k: v.double() for k, v in train.load(ARTIFACTS / "adapter-1.safetensors").items()}
    jbase = {k: jax.numpy.asarray(v.numpy()) for k, v in base.items()}
    jlora = {k: jax.numpy.asarray(v.numpy()) for k, v in lora.items()}
    yield base, lora, jbase, jlora
    jax.config.update("jax_enable_x64", False)


def test_same_outputs_for_200_requests(both):
    base, lora, jbase, jlora = both
    x, _, _ = model.encode(data.build()["testing"][:200])
    here = model.forward(base, lora, torch.from_numpy(x)).numpy()
    there = np.asarray(jax.jit(jax.vmap(jaxnet.forward, in_axes=(None, None, 0)))(jbase, jlora, x))
    assert here.dtype == there.dtype == np.float64
    largest = np.abs(here - there).max()
    print(f"largest difference in outputs: {largest:.2e}")
    assert largest < 1e-9


def test_same_gradients_for_20_examples(both):
    base, lora, jbase, jlora = both
    x, y, start = model.encode(data.build()["training"][:20])
    there = jaxnet.per_example_grads(jlora, jbase, x, y, start)
    largest = 0.0
    for i in range(20):
        leaves = {k: v.clone().requires_grad_(True) for k, v in lora.items()}
        one = slice(i, i + 1)
        model.losses(base, leaves, torch.from_numpy(x[one]), torch.from_numpy(y[one]),
                     torch.from_numpy(start[one])).sum().backward()
        largest = max(largest, *(float(np.abs(leaves[k].grad.numpy() - np.asarray(there[k][i])).max()) for k in leaves))
    print(f"largest difference in gradients: {largest:.2e}")
    assert largest < 1e-9


def test_the_merged_adapter_answers_as_the_adapter_does(both):
    base, lora, *_ = both
    x, _, _ = model.encode(data.build()["testing"][:200])
    x = torch.from_numpy(x)
    assert torch.allclose(model.forward(model.merge(base, lora), None, x), model.forward(base, lora, x), atol=1e-9)
