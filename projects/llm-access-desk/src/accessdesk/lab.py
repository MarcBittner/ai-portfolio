import heapq
import random

from .retry import delay

TRIES = 6


def run(strategy, burst, limit_per_min):
    """A burst of `burst` calls against a token bucket, on a virtual clock."""
    rate = limit_per_min / 60
    size = max(1.0, limit_per_min / 6)
    rand = random.Random(7).random
    tokens, last = size, 0.0
    queue = [(max(0.0, (i + 1 - size) / rate) if strategy == "paced" else 0.0, i, 0) for i in range(burst)]
    heapq.heapify(queue)
    ok = limited = sent = failed = 0
    done_at = 0.0
    while queue:
        t, i, attempt = heapq.heappop(queue)
        tokens, last = min(size, tokens + (t - last) * rate), t
        sent += 1
        if tokens >= 1 - 1e-9:
            tokens -= 1
            ok += 1
            done_at = max(done_at, t)
            continue
        limited += 1
        if strategy == "none" or attempt == TRIES - 1:
            failed += 1
            continue
        wait = 0.05 if strategy == "instant" else delay(attempt, (1 - tokens) / rate, rand=rand)
        heapq.heappush(queue, (t + wait, i, attempt + 1))
    return {"strategy": strategy, "succeeded": ok, "gave_up": failed, "refused_429": limited, "requests_sent": sent,
            "seconds": round(done_at, 1)}


def compare(burst, limit_per_min):
    return [run(s, burst, limit_per_min) for s in ("none", "instant", "backoff", "paced")]
