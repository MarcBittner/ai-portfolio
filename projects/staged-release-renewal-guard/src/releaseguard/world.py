"""Made-up users of a made-up sleep and habit app, and the events their phones and browsers send."""

import random

from .assign import in_new

HORIZON = 14

# Per release: users, then (old version, new version) for each behavior.
RELEASES = {
    "android": {"users": 130_000, "renew": (0.82, 0.735), "cancel": (0.030, 0.030),
                "crash": (0.010, 0.006), "trial": (0.060, 0.075)},
    "ios": {"users": 140_000, "renew": (0.820, 0.832), "cancel": (0.030, 0.029),
            "crash": (0.008, 0.007), "trial": (0.060, 0.063)},
    "web": {"users": 5_000, "renew": (0.80, 0.81), "cancel": (0.030, 0.030),
            "crash": (0.006, 0.005), "trial": (0.050, 0.055)},
}


def events(release: str, share: int, scale: float = 1.0, seed: int = 7):
    """Yields events. The same user draws the same luck whatever the share."""
    spec = RELEASES[release]
    rng = random.Random(f"{seed}:{release}")
    for user in range(int(spec["users"] * scale)):
        new = in_new(release, user, share)
        arm = 1 if new else 0
        version = "new" if new else "old"
        first = 1 if rng.random() < 0.45 else min(HORIZON, 2 + int(rng.expovariate(0.45)))
        sub = rng.random() < 0.5
        renews_on = rng.randint(1, 30) if sub else None
        happened = [("exposure", first, {"sub": sub, "renews_on": renews_on})]
        luck_renew, luck_cancel, luck_trial, luck_pay = (rng.random() for _ in range(4))
        if sub:
            cancel_day = rng.randint(first, HORIZON)
            canceled = luck_cancel < spec["cancel"][arm]
            if canceled:
                happened.append(("cancel", cancel_day, {}))
            if first <= renews_on <= HORIZON and luck_renew < spec["renew"][arm] \
                    and not (canceled and cancel_day < renews_on):
                happened.append(("renewal", renews_on, {}))
        else:
            trial_day = min(HORIZON, first + rng.randint(0, 2))
            if luck_trial < spec["trial"][arm]:
                happened.append(("trial_start", trial_day, {}))
                if luck_pay < 0.4 and trial_day + 7 <= HORIZON:
                    happened.append(("payment", trial_day + 7, {}))
        # A few phones crash much more often than the rest; the average stays at the stated rate.
        shaky = rng.random() < 0.1
        crash_rate = spec["crash"][arm] * (5.5 if shaky else 0.5)
        for _ in range(rng.choice((1, 2, 2, 3, 4, 6))):
            day = rng.randint(first, HORIZON)
            happened.append(("app_start", day, {}))
            if rng.random() < crash_rate:
                happened.append(("crash", day, {}))
        for n, (kind, day, extra) in enumerate(happened):
            offline = rng.random()
            sent = day + (1 if offline < 0.02 else 2 if offline < 0.03 else 0)
            event = {"id": f"{user}-{n}", "user": user, "kind": kind, "day": day, "sent": sent,
                     "version": version, **extra}
            yield event
            if rng.random() < 0.02:
                yield event
