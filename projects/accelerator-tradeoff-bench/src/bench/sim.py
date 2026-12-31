"""Discrete-event simulation of request scheduling, with step times from the analytical model."""
import random
from math import ceil, inf

from .model import Chip, Load, Net, accepted_per_step, max_batch, prefill_s, step


def requests(rate: float, load: Load, count: int, seed: int) -> list[tuple[float, int, int]]:
    rnd = random.Random(seed)
    at, out = 0.0, []
    for _ in range(count):
        at += rnd.expovariate(rate)
        prompt = max(64, int(load.context * rnd.lognormvariate(0, 0.6)))
        out.append((at, prompt, max(16, int(rnd.expovariate(1 / load.output)))))
    return out


def run(net: Net, chip: Chip, chips: int, load: Load, rate: float, continuous: bool = True,
        count: int = 200, seed: int = 7) -> dict:
    limit = min(load.batch, max_batch(net, chip, chips, load))
    if limit < 1:
        raise ValueError("The model and one request do not fit in this memory. Add chips.")
    queue = requests(rate, load, count, seed)
    per_step = accepted_per_step(load)
    now, nxt, busy = 0.0, 0, 0.0
    running: list[list[float]] = []  # [tokens left, context]
    waits, done, tokens, slot_time, decoding = [], 0, 0, 0.0, 0.0
    while done < count:
        if continuous or not running:
            while nxt < count and len(running) < limit and queue[nxt][0] <= now:
                at, prompt, out = queue[nxt]
                cost = prefill_s(net, chip, chips, load, prompt)
                now += cost
                busy += cost
                waits.append(now - at)
                running.append([out, prompt])
                tokens += out
                nxt += 1
        if not running:
            now = max(now, queue[nxt][0])
            continue
        context = sum(r[1] for r in running) / len(running)
        took = step(net, chip, chips, load, len(running), context)["total"]
        steps = ceil(min(r[0] for r in running) / per_step)
        arrival = queue[nxt][0] if nxt < count else inf
        if continuous and len(running) < limit and arrival < inf:
            steps = min(steps, max(1, ceil((arrival - now) / took)))
        now += steps * took
        busy += steps * took
        decoding += steps * took
        slot_time += steps * took * len(running)
        for r in running:
            r[0] -= steps * per_step
            r[1] += steps * per_step
        done += sum(r[0] <= 0 for r in running)
        running = [r for r in running if r[0] > 0]
    waits.sort()
    return {
        "requests": count,
        "p50_first_s": waits[count // 2],
        "p95_first_s": waits[int(count * 0.95)],
        "tokens_s": tokens / now,
        "busy_pct": busy / now * 100,
        "mean_batch": slot_time / decoding,
        "batch_limit": limit,
    }
