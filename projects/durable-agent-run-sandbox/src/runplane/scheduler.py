"""Which queued run gets the next free worker."""

TENANT_QUOTA = 2


def pick(queued: list[dict], running: dict[str, int], quota: int = TENANT_QUOTA, policy: str = "fair"):
    """queued is oldest-first. fair: the tenant with the fewest running runs goes next, under its quota."""
    if policy == "fifo":
        return queued[0] if queued else None
    eligible = [r for r in queued if running.get(r["tenant"], 0) < quota]
    return min(eligible, key=lambda r: running.get(r["tenant"], 0), default=None)


def simulate(policy: str, slots: int = 4, noisy: int = 16, quiet: int = 2, seconds: int = 10) -> dict:
    """A noisy tenant submits first; a quiet one arrives just after. Returns mean wait per tenant."""
    queued = [{"tenant": "noisy", "at": 0} for _ in range(noisy)]
    queued += [{"tenant": "quiet", "at": 0} for _ in range(quiet)]
    active: list[tuple[int, str]] = []
    waits: dict[str, list[int]] = {"noisy": [], "quiet": []}
    now = 0
    while queued or active:
        active = [a for a in active if a[0] > now]
        while len(active) < slots:
            running: dict[str, int] = {}
            for _, tenant in active:
                running[tenant] = running.get(tenant, 0) + 1
            chosen = pick(queued, running, policy=policy)
            if chosen is None:
                break
            queued.remove(chosen)
            waits[chosen["tenant"]].append(now - chosen["at"])
            active.append((now + seconds, chosen["tenant"]))
        now += 1
    return {t: round(sum(w) / len(w), 1) for t, w in waits.items()}
