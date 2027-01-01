"""Which training examples pushed the model away from the right answers.

TracIn: for each saved checkpoint, the dot product of one training example's gradient with the gradient of the
requests answered wrongly, measured against their RIGHT commands, times the learning rate. A positive product
means a step on the example helped those requests. A harmful example gives a negative one, so harm is the
negated sum.
"""

from pathlib import Path

import jax.numpy as jnp
import numpy as np
from safetensors.numpy import load_file

from . import jaxnet, model


def read(path: Path) -> dict:
    return {k: jnp.asarray(v) for k, v in load_file(path).items()}


def read_checkpoint(path: Path) -> dict:
    flat = read(path)
    out = {part: {k.split("/", 1)[1]: v for k, v in flat.items() if k.startswith(part + "/")}
           for part in ("lora", "m", "v")}
    out["lr"] = float(flat["lr"])
    return out


def _flat(tree):
    return jnp.concatenate([tree[k].reshape(-1) for k in sorted(tree)])


def _unit(a):
    return a / (jnp.linalg.norm(a, axis=-1, keepdims=True) + 1e-12)


def harm(base, checkpoints, train, failed) -> dict[str, np.ndarray]:
    """One harm score per training example, plain and in the form fitted to Adam.

    train and failed are (token ids, command ids, start); failed carries the right commands.
    """
    plain = adam = 0.0
    for point in checkpoints:
        grads = jaxnet.flat_grads(point["lora"], base, *train)
        target = jaxnet.flat_grads(point["lora"], base, *failed).mean(0)
        plain = plain - point["lr"] * grads @ target
        # As in the LESS code: the training gradient takes Adam's next step from the checkpoint's moments,
        # and both sides are brought to length one.
        m = model.BETA1 * _flat(point["m"]) + (1 - model.BETA1) * grads
        v = model.BETA2 * _flat(point["v"]) + (1 - model.BETA2) * jnp.square(grads)
        adam = adam - point["lr"] * _unit(m / jnp.sqrt(v + model.EPS)) @ _unit(target)
    return {"tracin": np.asarray(plain), "less": np.asarray(adam)}
