"""The network: a page is the mean of the word vectors of its title plus the day gap; two transformer layers."""

import jax
import jax.numpy as jnp
import numpy as np

from lookfinder import count, world
from lookfinder.net import HEADS, LAYERS, PAD, PAGE_WORDS, WIDTH

FF = 128


def init(seed):
    rng = np.random.default_rng(seed)

    def normal(*shape, scale):
        return (rng.standard_normal(shape) * scale).astype(np.float32)

    w = {"words": normal(len(count.WORDS) + 1, WIDTH, scale=0.5), "ages": normal(world.DAYS + 1, WIDTH, scale=0.25)}
    for i in range(LAYERS):
        for name in "qkvo":
            w[f"{i}.{name}"] = normal(WIDTH, WIDTH, scale=0.1 if name != "o" else 0.05)
        for name in ("n1", "n2"):
            w[f"{i}.{name}s"] = np.ones(WIDTH, np.float32)
            w[f"{i}.{name}b"] = np.zeros(WIDTH, np.float32)
        w[f"{i}.f1"], w[f"{i}.b1"] = normal(WIDTH, FF, scale=0.12), np.zeros(FF, np.float32)
        w[f"{i}.f2"], w[f"{i}.b2"] = normal(FF, WIDTH, scale=0.05), np.zeros(WIDTH, np.float32)
    w["ns"], w["nb"] = np.ones(WIDTH, np.float32), np.zeros(WIDTH, np.float32)
    w["out"] = normal(WIDTH, WIDTH, scale=0.125)
    return w


def _norm(x, scale, shift):
    x = x - x.mean(-1, keepdims=True)
    return x / jnp.sqrt((x * x).mean(-1, keepdims=True) + 1e-5) * scale + shift


def forward(w, pages, ages):
    batch, length = pages.shape
    mask = pages != PAD
    words = jnp.asarray(PAGE_WORDS)[pages]
    known = (words > 0)[..., None]
    x = (w["words"][words] * known).sum(2) / jnp.maximum(known.sum(2), 1) + w["ages"][ages]
    blocked = jnp.where(mask, 0.0, -1e9)[:, None, None, :]
    for i in range(LAYERS):
        h = _norm(x, w[f"{i}.n1s"], w[f"{i}.n1b"])
        q, k, v = (
            (h @ w[f"{i}.{name}"]).reshape(batch, length, HEADS, WIDTH // HEADS).transpose(0, 2, 1, 3)
            for name in "qkv"
        )
        a = jax.nn.softmax(q @ k.transpose(0, 1, 3, 2) / np.sqrt(WIDTH // HEADS) + blocked, axis=-1)
        x = x + (a @ v).transpose(0, 2, 1, 3).reshape(batch, length, WIDTH) @ w[f"{i}.o"]
        h = _norm(x, w[f"{i}.n2s"], w[f"{i}.n2b"])
        x = x + jnp.maximum(h @ w[f"{i}.f1"] + w[f"{i}.b1"], 0) @ w[f"{i}.f2"] + w[f"{i}.b2"]
    x = _norm(x, w["ns"], w["nb"])
    pooled = (x * mask[..., None]).sum(1) / jnp.maximum(mask.sum(1), 1)[:, None]
    out = pooled @ w["out"]
    return out / jnp.maximum(jnp.linalg.norm(out, axis=-1, keepdims=True), 1e-12)


def loss(w, batch, temperature, axis=None, gather_gradient=True):
    """InfoNCE both ways. With `axis`, this device holds a share and the others' visitors are wrong answers too.

    `gather_gradient=False` is the usual mistake, kept so that a test can show what it changes.
    """
    past = forward(w, batch[0], batch[1])
    following = forward(w, batch[2], batch[3])
    rows = past.shape[0]
    every_past, every_following, offset = past, following, 0
    if axis is not None:
        offset = jax.lax.axis_index(axis) * rows
        every_past, every_following = (jax.lax.all_gather(x, axis).reshape(-1, WIDTH) for x in (past, following))
        if not gather_gradient:
            every_past, every_following = (jax.lax.stop_gradient(x) for x in (every_past, every_following))
    right = offset + jnp.arange(rows)

    def one_way(a, b):
        logits = jax.nn.log_softmax(a @ b.T / temperature, axis=-1)
        return -logits[jnp.arange(rows), right].mean()

    return (one_way(past, every_following) + one_way(following, every_past)) / 2


def device_grads(w, batch, temperature, gather_gradient=True):
    """Runs inside pmap with axis "devices": the loss and gradient of the whole batch."""
    value, grads = jax.value_and_grad(loss)(w, batch, temperature, "devices", gather_gradient)
    return jax.lax.pmean((value, grads), "devices")
