"""How often the rule is wrong, measured on many made-up releases. Needs numpy (a development tool).

Each release is drawn user by user with the same definitions as the pipeline, without the HTTP step.
"""

import argparse

import numpy as np

from .rules import MIN_UNITS, Arm, decide

USERS = 100_000
DAYS = 14
SHARE = 10
MARGIN = 3
BASE = {"renew": 0.82, "cancel": 0.03, "crash": 0.01, "trial": 0.06}


def release(rng: np.random.Generator, fall: float) -> list[tuple[Arm, Arm]]:
    new = rng.random(USERS) < SHARE / 100
    first = np.where(rng.random(USERS) < 0.45, 1, np.minimum(DAYS, 2 + rng.exponential(1 / 0.45, USERS).astype(int)))
    sub = rng.random(USERS) < 0.5
    renews_on = rng.integers(1, 31, USERS)
    renewed = rng.random(USERS) < BASE["renew"] - fall * new
    cancel = sub & (rng.random(USERS) < BASE["cancel"])
    cancel_day = rng.integers(first, DAYS + 1)
    trial = ~sub & (rng.random(USERS) < BASE["trial"])
    trial_day = np.minimum(DAYS, first + rng.integers(0, 3, USERS))
    starts = rng.choice(np.array((1, 2, 2, 3, 4, 6)), USERS)
    crashes = rng.binomial(starts, BASE["crash"] * np.where(rng.random(USERS) < 0.1, 5.5, 0.5))
    # Canceling before the renewal day means no renewal.
    renewed &= ~(cancel & (cancel_day < renews_on))

    def by_day(days, mask, weight=None):
        w = None if weight is None else weight[mask]
        return np.cumsum(np.bincount(days[mask], weights=w, minlength=40)[:DAYS + 1])[1:]

    # A renewal is judged two days after it falls due, as in the pipeline.
    due_day = renews_on + 2
    arms = []
    for members in (new, ~new):
        due = members & sub & (renews_on >= first)
        columns = [
            by_day(first, members), by_day(first, members & ~sub), by_day(trial_day, members & trial),
            np.zeros(DAYS), by_day(first, members & sub), by_day(cancel_day, members & cancel),
            by_day(due_day, due), by_day(due_day, due & renewed), by_day(first, members, starts),
            by_day(first, members, crashes), by_day(first, members, starts**2),
            by_day(first, members, crashes**2), by_day(first, members, starts * crashes),
        ]
        arms.append([Arm(*(int(c[d]) for c in columns)) for d in range(DAYS)])
    return list(zip(*arms))


def naive_stops(series: list[tuple[Arm, Arm]]) -> bool:
    """What is often done: every day, stop if any guard looks worse with a one-sided p below 0.05."""
    for new, old in series:
        checks = (
            (new.renewed, new.due, old.renewed, old.due, 1),
            (new.cancels, new.subs, old.cancels, old.subs, -1),
            (new.starts - new.crashes, new.starts, old.starts - old.crashes, old.starts, 1),
        )
        for x1, n1, x0, n0, sign in checks:
            if min(n1, n0) < MIN_UNITS:
                continue
            pooled = (x1 + x0) / (n1 + n0)
            spread = (pooled * (1 - pooled) * (1 / n1 + 1 / n0)) ** 0.5
            if spread and sign * (x1 / n1 - x0 / n0) / spread < -1.645:
                return True
    return False


def run(releases: int, fall: float, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    stop_days, went, naive = [], 0, 0
    for _ in range(releases):
        series = release(rng, fall)
        result = decide(series, SHARE, MARGIN)
        if result["verdict"] == "stop":
            stop_days.append(result["decided_on"])
        went += result["verdict"] == "go"
        naive += naive_stops(series)
    return {
        "releases": releases, "stopped": len(stop_days) / releases, "went": went / releases,
        "waiting": (releases - len(stop_days) - went) / releases, "naive_stopped": naive / releases,
        "median_stop_day": float(np.median(stop_days)) if stop_days else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--releases", type=int, default=2000)
    args = parser.parse_args()
    print(f"{args.releases} made-up releases per row, {USERS:,} users, {SHARE}% on the new version, {DAYS} days, "
          f"accepted fall {MARGIN} points")
    print("renewals fell | stopped | to everyone | still waiting | median stop day | naive daily p<0.05 stopped")
    for seed, fall in enumerate((0.0, 0.03, 0.05, 0.08), 1):
        r = run(args.releases, fall, seed)
        print(f"{fall * 100:>4.0f} points   | {r['stopped']:7.1%} | {r['went']:11.1%} | {r['waiting']:13.1%} | "
              f"{r['median_stop_day'] or '-'!s:>15} | {r['naive_stopped']:.1%}")


if __name__ == "__main__":
    main()
