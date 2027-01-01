"""The same network as model.py, in JAX, for one request at a time so that vmap can lay it over many."""

import math

import jax
import jax.numpy as jnp

from . import model


def _norm(x, scale, shift):
    mean = x.mean(-1, keepdims=True)
    var = jnp.square(x - mean).mean(-1, keepdims=True)
    return (x - mean) / jnp.sqrt(var + 1e-5) * scale + shift


def forward(p, lora, x):
    """Logits for every position of one row of token ids."""
    length, head = x.shape[0], model.WIDTH // model.HEADS
    h = p["embed"][x] + p["position"][:length]
    causal = jnp.tril(jnp.ones((length, length), dtype=bool))
    for i in range(model.LAYERS):
        z = _norm(h, p[f"{i}.attn_scale"], p[f"{i}.attn_shift"])
        q, k, v = z @ p[f"{i}.q"], z @ p[f"{i}.k"], z @ p[f"{i}.v"]
        if lora is not None:
            q = q + (z @ lora[f"{i}.q.a"]) @ lora[f"{i}.q.b"] * (model.ALPHA / model.RANK)
            v = v + (z @ lora[f"{i}.v.a"]) @ lora[f"{i}.v.b"] * (model.ALPHA / model.RANK)
        q, k, v = (t.reshape(length, model.HEADS, head).transpose(1, 0, 2) for t in (q, k, v))
        scores = q @ k.transpose(0, 2, 1) / math.sqrt(head)
        weights = jax.nn.softmax(jnp.where(causal, scores, -1e9), axis=-1)
        h = h + (weights @ v).transpose(1, 0, 2).reshape(length, model.WIDTH) @ p[f"{i}.o"]
        z = _norm(h, p[f"{i}.ffn_scale"], p[f"{i}.ffn_shift"])
        up = jax.nn.relu(z @ p[f"{i}.up"] + p[f"{i}.up_bias"])
        h = h + up @ p[f"{i}.down"] + p[f"{i}.down_bias"]
    return _norm(h, p["final_scale"], p["final_shift"]) @ p["out"] + p["out_bias"]


def loss(lora, base, x, y, start):
    logits = forward(base, lora, x)[start + jnp.arange(3)]
    return -jnp.take_along_axis(jax.nn.log_softmax(logits), y[:, None], axis=1).mean()


# The one compiled step: a gradient over the adapter for every request at once.
per_example_grads = jax.jit(jax.vmap(jax.grad(loss), in_axes=(None, None, 0, 0, 0)))


def flat_grads(lora, base, x, y, start, chunk: int = 500):
    """Rows of adapter gradients, one per request, in the order of the sorted adapter names."""
    rows = []
    for i in range(0, len(x), chunk):
        part = slice(i, i + chunk)
        n = len(x[part])
        pad = [jnp.concatenate([a[part], jnp.repeat(a[part][:1], chunk - n, axis=0)]) for a in (x, y, start)]
        grads = per_example_grads(lora, base, *pad)
        rows.append(jnp.concatenate([grads[k].reshape(chunk, -1) for k in sorted(grads)], axis=1)[:n])
    return jnp.concatenate(rows)
