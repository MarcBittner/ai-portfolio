"""A very small image model that runs for real on a CPU.

It is a diffusion sampler whose denoiser is exact: the training set is a few hundred drawn
pictures, so the best guess for a noisy input is a weighted mean of them. The failures a change
causes here (half-precision overflow, a step cache on a short schedule, rounding that leads to
another picture) come out of the arithmetic. They are not scripted.
"""

from functools import lru_cache

import numpy as np

SIDE = 24
PROMPTS = (
    "sunrise over hills",
    "sailing boat at noon",
    "red mug on a table",
    "city at night",
    "snowy pine",
    "fried egg on a plate",
)
VARIANTS = 28


def _canvas(top, bottom):
    ramp = np.linspace(0, 1, SIDE)[:, None, None]
    return (np.array(top) * (1 - ramp) + np.array(bottom) * ramp) * np.ones((SIDE, SIDE, 3))


def _disc(img, cy, cx, r, colour):
    y, x = np.mgrid[0:SIDE, 0:SIDE]
    cover = np.clip(r - np.hypot(y - cy, x - cx) + 0.5, 0, 1)[..., None]
    return img * (1 - cover) + np.array(colour) * cover


def _box(img, y0, y1, x0, x1, colour):
    img[max(0, int(y0)) : int(y1), max(0, int(x0)) : int(x1)] = colour
    return img


def _draw(prompt, rng):
    shift = rng.uniform(-1, 1, 4)
    y, x = np.mgrid[0:SIDE, 0:SIDE]
    if prompt == 0:
        img = _canvas((0.35, 0.3, 0.55), (0.98, 0.6, 0.3))
        img = _disc(img, 11 + 2 * shift[0], 12 + 5 * shift[1], 3.5 + shift[2], (1, 0.93, 0.6))
        img[y > 16 + 2 * np.sin(x / 4 + 3 * shift[3])] = (0.16, 0.32, 0.2)
    elif prompt == 1:
        img = _canvas((0.45, 0.72, 0.95), (0.7, 0.88, 0.97))
        img[y > 16] = (0.08, 0.33, 0.55)
        cx = 12 + 4 * shift[0]
        height = 9 + 2 * shift[1]
        img[(y < 16) & (y > 16 - height) & (abs(x - cx) < (y - 16 + height) / 2)] = (0.97, 0.96, 0.92)
        img = _box(img, 16, 18, cx - 5, cx + 6, (0.6, 0.25, 0.12))
    elif prompt == 2:
        img = _canvas((0.86, 0.82, 0.76), (0.78, 0.72, 0.65))
        img[y > 17] = (0.45, 0.3, 0.2)
        cx, top = 10 + 3 * shift[0], 8 + 2 * shift[1]
        img = _disc(img, top + 5, cx + 5, 3.4, (0.72, 0.1, 0.1))
        img = _disc(img, top + 5, cx + 5, 1.7, (0.82, 0.77, 0.7))
        img = _box(img, top, 18, cx - 5, cx + 5, (0.8, 0.13 + 0.05 * shift[2], 0.12))
    elif prompt == 3:
        img = _canvas((0.03, 0.04, 0.14), (0.12, 0.1, 0.28))
        for i in range(5):
            top = 7 + 4 * rng.random() + 2 * shift[0]
            img = _box(img, top, SIDE, 5 * i, 5 * i + 4, (0.1, 0.11, 0.16))
            for wy in range(int(top) + 2, SIDE - 1, 3):
                if rng.random() < 0.6:
                    img = _box(img, wy, wy + 1, 5 * i + 1, 5 * i + 3, (0.95, 0.8, 0.4))
    elif prompt == 4:
        img = _canvas((0.62, 0.74, 0.86), (0.85, 0.9, 0.96))
        img[y > 18 + shift[0]] = (0.97, 0.98, 1.0)
        cx = 12 + 4 * shift[1]
        for tier in range(3):
            top = 3 + 5 * tier + shift[2]
            tree = (y >= top) & (y < top + 6) & (abs(x - cx) < (y - top) * 0.9 + 0.6)
            img[tree] = (0.1, 0.34, 0.24)
            img[tree & (y < top + 2)] = (0.98, 0.99, 1.0)
    else:
        img = _canvas((0.3, 0.42, 0.44), (0.24, 0.34, 0.36))
        img = _disc(img, 14, 12, 9.5, (0.93, 0.93, 0.9))
        img = _disc(img, 13 + 2 * shift[0], 12 + 3 * shift[1], 4 + shift[2], (0.96, 0.83, 0.16))
    return img * (0.93 + 0.1 * rng.random())


@lru_cache(maxsize=1)
def training_set():
    """(prompts, variants, pixels), values around 0..1.03."""
    rng = np.random.default_rng(11)
    return np.array(
        [[_draw(p, rng).ravel() for _ in range(VARIANTS)] for p in range(len(PROMPTS))],
        dtype=np.float32,
    )


@lru_cache(maxsize=1)
def _norms():
    return (training_set() ** 2).sum(-1)


def _to_bf16(a):
    """Cut a float32 to the 8 significant bits a bfloat16 keeps, rounding to nearest."""
    bits = np.ascontiguousarray(a, np.float32).view(np.uint32)
    return ((bits + 0x8000) & 0xFFFF0000).view(np.float32)


# How far the denoiser blurs between pictures that look alike: an imperfect model.
SOFTNESS = 1.1


def _denoise(x, sigma, prompt, attention):
    """Weighted mean of the prompt's pictures. x is (batch, pixels)."""
    data = training_set()
    norms = _norms()
    out = np.empty_like(x)
    for p in np.unique(prompt):
        rows = prompt == p
        d2 = norms[p] - 2 * x[rows] @ data[p].T
        logits = -d2 / (2 * (sigma**2 + SOFTNESS**2))
        logits -= logits.mean(1, keepdims=True)
        if attention == "fp16":
            logits = logits.astype(np.float16).astype(np.float32)
        elif attention == "bf16":
            logits = _to_bf16(logits)
        logits -= logits.max(1, keepdims=True)
        w = np.exp(logits)
        out[rows] = (w / w.sum(1, keepdims=True)) @ data[p]
    return out


def sigmas(steps, top):
    ramp = np.linspace(0, 1, steps)
    s = (top ** (1 / 5) + ramp * (0.3 ** (1 / 5) - top ** (1 / 5))) ** 5
    return np.append(s, 0.0)


def sample(steps, top, seeds, prompt, cache_every=0, attention="fp32", jitter=None):
    """Euler sampler. cache_every=n reuses the last denoiser output on each nth step.

    Returns the latents and how many times the denoiser ran.
    """
    noise = np.stack([np.random.default_rng(1000 + int(s)).standard_normal(SIDE * SIDE * 3) for s in seeds])
    sched = sigmas(steps, top)
    x = (0.5 + noise * sched[0]).astype(np.float32)
    calls, d = 0, None
    for i in range(steps):
        if cache_every and i and (i + 1) % cache_every == 0:
            pass
        else:
            d = _denoise(x, sched[i], prompt, attention)
            if jitter is not None:
                d = d + jitter.standard_normal(d.shape).astype(np.float32) * 2e-3
            calls += 1
        x = x + np.float32((sched[i + 1] - sched[i]) / sched[i]) * (x - d)
    return x, calls


FP16_LIMIT = 65504.0


def decode(latents, gain, precision):
    """Latents to pixels: scale up, divide by the picture's energy, scale back.

    In fp16 a value above 255.9 squares to infinity, the division gives 0 * inf, and the whole
    picture turns into NaN. bf16 has the range of fp32 and only loses digits.

    Also returns, per picture, how much of the number format's range the largest square used.
    """
    acts = latents * np.float32(gain)
    used = np.zeros(len(acts))
    if precision == "fp16":
        used = np.abs(acts).max(1).astype(float) ** 2 / FP16_LIMIT
        acts = acts.astype(np.float16)
    elif precision == "bf16":
        acts = _to_bf16(acts)
    with np.errstate(over="ignore", invalid="ignore"):
        energy = np.sqrt((acts * acts).mean(1, keepdims=True))
        out = (acts / energy) * energy
    return out.astype(np.float32) / np.float32(gain), used


def score(pixels, prompt):
    """Quality per picture, and whether it is broken.

    100 is one of the clean pictures for the prompt; 0 is as far off as their plain average.
    """
    data = training_set()
    broken = ~np.isfinite(pixels).all(1)
    quality = np.full(len(pixels), np.nan)
    for i in np.flatnonzero(~broken):
        ref = data[prompt[i]]
        dist = np.sqrt(((ref - pixels[i]) ** 2).mean(1).min())
        blur = np.sqrt(((ref - ref.mean(0)) ** 2).mean(1)).mean()
        quality[i] = 100 * (1 - min(1.0, dist / blur))
    return quality, broken
