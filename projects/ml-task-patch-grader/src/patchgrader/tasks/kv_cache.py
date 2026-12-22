import math
import time

import torch

from patchgrader.spec import Check, Patch, Task

VOCAB, DIM, PROMPT, MAX_LEN = 64, 96, 24, 256


def build_model():
    gen = torch.Generator().manual_seed(11)

    def w(*shape, std):
        return torch.randn(*shape, generator=gen) * std

    return {
        "tok": w(VOCAB, DIM, std=1.0),
        "pos": w(MAX_LEN, DIM, std=1.0),
        "layers": [
            {
                "q": w(DIM, DIM, std=DIM**-0.5),
                "k": w(DIM, DIM, std=DIM**-0.5),
                "v": w(DIM, DIM, std=DIM**-0.5),
                "f": w(DIM, DIM, std=DIM**-0.5),
            }
            for _ in range(4)
        ],
        "head": w(DIM, VOCAB, std=DIM**-0.5),
    }


def forward(model, tokens, start, cache, stats):
    """Run `tokens` at positions start.. and return the logits of the last one."""
    stats["positions"] += len(tokens)
    x = model["tok"][tokens] + model["pos"][start : start + len(tokens)]
    for i, layer in enumerate(model["layers"]):
        q, k, v = x @ layer["q"], x @ layer["k"], x @ layer["v"]
        if cache is not None:
            if i in cache:
                k = torch.cat([cache[i][0], k])
                v = torch.cat([cache[i][1], v])
            cache[i] = (k, v)
        scores = q @ k.T / math.sqrt(DIM)
        past = len(k) - len(q)
        mask = torch.ones_like(scores, dtype=torch.bool).tril(past)
        x = x + torch.softmax(scores.masked_fill(~mask, float("-inf")), dim=-1) @ v
        x = x + torch.tanh(x @ layer["f"])
    return x[-1] @ model["head"]


def original(model, prompt, steps, stats):
    seq = list(prompt)
    for _ in range(steps):
        seq.append(int(forward(model, torch.tensor(seq), 0, None, stats).argmax()))
    return seq[len(prompt) :]


def cache_no_offset(model, prompt, steps, stats):
    cache, seq, feed = {}, list(prompt), list(prompt)
    for _ in range(steps):
        nxt = int(forward(model, torch.tensor(feed), 0, cache, stats).argmax())
        seq.append(nxt)
        feed = [nxt]
    return seq[len(prompt) :]


def short_window(model, prompt, steps, stats):
    seq = list(prompt)
    for _ in range(steps):
        window = seq[-8:]
        logits = forward(model, torch.tensor(window), len(seq) - len(window), None, stats)
        seq.append(int(logits.argmax()))
    return seq[len(prompt) :]


def kv_cache(model, prompt, steps, stats):
    cache, seq, feed = {}, list(prompt), list(prompt)
    for _ in range(steps):
        start = len(seq) - len(feed)
        nxt = int(forward(model, torch.tensor(feed), start, cache, stats).argmax())
        seq.append(nxt)
        feed = [nxt]
    return seq[len(prompt) :]


def timed(fn, model, prompt, steps):
    best, out, stats = float("inf"), [], {}
    for _ in range(2):
        stats = {"positions": 0}
        started = time.perf_counter()
        result = fn(model, prompt, steps, stats)
        best = min(best, time.perf_counter() - started)
        out.append(result)
    return out, stats["positions"], best


def run(patch: Patch, steps: float):
    steps = int(steps)
    model = build_model()
    gen = torch.Generator().manual_seed(3)
    prompt = torch.randint(0, VOCAB, (PROMPT,), generator=gen).tolist()
    with torch.inference_mode():
        ref, _, ref_time = timed(original, model, prompt, steps)
        out, positions, elapsed = timed(patch.code, model, prompt, steps)
    agree = next((i for i, (a, b) in enumerate(zip(out[0], ref[0])) if a != b), steps)
    budget = PROMPT + steps - 1
    checks = [
        Check(
            "Same tokens as the reference",
            f"{agree} of {steps} match before the first difference" if agree < steps
            else f"all {steps} match",
            "every token identical",
            agree == steps,
        ),
        Check(
            "Work per generated token",
            f"{positions} token positions through the model",
            f"at most {budget}",
            positions <= budget,
        ),
        Check(
            "Throughput",
            f"{steps / elapsed:,.0f} tokens/s, reference {steps / ref_time:,.0f}",
            "at least 1.5x the reference",
            ref_time / elapsed >= 1.5,
        ),
        Check("Same result on a second run", "identical" if out[0] == out[1] else "differs",
              "identical", out[0] == out[1]),
    ]
    return checks, f"{len(model['layers'])}-layer decoder, prompt of {PROMPT} tokens, greedy decoding."


TASK = Task(
    id="kv-cache",
    title="Inference is too slow",
    symptom="Generation reruns the whole sequence for every new token, so each token is slower "
    "than the one before.",
    spec="Output must match the uncached reference token for token, feed each position through "
    "the model once, and run at least 1.5 times faster.",
    patches=(
        Patch("original", "Original code", "Recomputes everything.", original),
        Patch("nooffset", "Patch A: cache keys and values", "Feeds only the new token.",
              cache_no_offset),
        Patch("window", "Patch B: keep the last 8 tokens", "Bounds the cost per token.",
              short_window),
        Patch("cache", "Patch C: cache with position offset",
              "Feeds only the new token, at its true position.", kv_cache),
    ),
    run=run,
    knob={"label": "Tokens to generate", "default": 96, "min": 48, "max": 200},
)
