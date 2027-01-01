"""The two made-up weeks on the page, and random weeks for the count."""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np

from .model import KEYS, LIST
from .sim import (
    LEAK_SHARE,
    LIST_LIMIT,
    NOW_HOUR,
    Effect,
    Host,
    Rollout,
    Scenario,
    hour_of,
    simulate,
    solve_rate,
)

LIST_LEAK = 100 * LEAK_SHARE / LIST_LIMIT  # percent of the limit per new connection

CUSTOMERS = [
    "Online shop", "Retail bank", "Hospital group", "Airline", "Insurer", "Grocery chain", "Hotel chain",
    "Parcel carrier", "Phone company", "Game studio", "Power utility", "Streaming service", "Ticket seller",
    "Car rental", "Food delivery", "University", "Pharmacy chain", "Freight broker", "Payroll service",
    "Credit union", "Toll operator", "News site", "Fitness chain", "Furniture maker",
]
OWN_TITLES = ["new release", "configuration change", "new feature switched on", "database index added",
              "certificate replaced", "more servers added", "new report scheduled"]


def keys() -> list[str]:
    return [f"c{i:02d}" for i in range(len(CUSTOMERS))]


def when(month: int, day: int, hour: int) -> int:
    year = 2027 if month == 1 else 2026
    return hour_of(datetime(year, month, day, hour, tzinfo=UTC))


def _hosts(seed: int, peaks: dict[int, int]) -> list[Host]:
    rng = np.random.default_rng([seed, 9])
    out = []
    for i, name in enumerate(CUSTOMERS):
        out.append(Host(f"c{i:02d}", name, peaks.get(i, int(rng.integers(0, 24))), float(rng.uniform(0.65, 1.05)),
                        float(rng.uniform(0.002, 0.012)), float(rng.uniform(0.03, 0.06)),
                        float(rng.uniform(250, 520))))
    return out


def _own(changes: list[tuple[str, str, int]]) -> list[Rollout]:
    return [Rollout(f"own-{c}-{h}", title, "customer", {c: h}) for c, title, h in changes]


def _random_own(rng: np.random.Generator, skip_after: dict[str, int]) -> list[tuple[str, str, int]]:
    out = []
    for c in keys():
        for _ in range(int(rng.integers(0, 3))):
            hour = int(rng.integers(NOW_HOUR - 29 * 24, NOW_HOUR - 2))
            if hour < skip_after.get(c, 10**9):
                out.append((c, str(rng.choice(OWN_TITLES)), hour))
    return out


def _shared(peaks_seed: int) -> list[Rollout]:
    """Updates by the service team that did no harm."""
    k = keys()
    wide = Rollout("netrules-1202", "Network rules update", "service team", {c: when(12, 2, 23) for c in k})
    agent = {}
    for c, d in [(0, 9), (1, 9), (3, 9), (5, 9), (9, 9), (12, 9), (13, 16), (15, 16), (17, 16), (19, 16)]:
        agent[k[c]] = when(12, d, 22)
    storage = {k[c]: when(12, 17, 1) for c in (0, 1, 2, 10, 11, 14, 16, 18, 20)}
    certs = {k[c]: when(12, 22, 3) for c in (4, 6, 8, 21, 23)}
    return [
        wide,
        Rollout("agent-1209", "Monitoring agent update", "service team", agent),
        Rollout("storage-1217", "Storage firmware update", "service team", storage),
        Rollout("certs-1222", "Certificate renewal", "service team", certs),
    ]


def _host_update() -> Rollout:
    k = keys()
    waves = {8: (0, 1, 3, 7), 11: (2, 4, 5), 14: (6, 8)}
    return Rollout("hostsw-1208", "Host software update", "service team",
                   {k[c]: when(12, day, 22) for day, group in waves.items() for c in group})


def week_one() -> Scenario:
    seed = 41
    # peaks in UTC: customer 3 is reached on the rise toward 15:00, customer 4 is busiest at 07:00
    peaks = {0: 15, 1: 9, 2: 2, 3: 15, 4: 7, 5: 20, 6: 13, 7: 11, 8: 17}
    hosts = _hosts(seed, peaks)
    hosts[6].weekend = 1.08  # a hotel chain is busiest at weekends
    update = _host_update()
    failing = ["c00", "c01", "c02"]
    own = [
        ("c00", "released a new checkout page", when(12, 21, 16)),
        ("c01", "changed its sign-in settings", when(12, 22, 18)),
        ("c02", "added a table to the nightly copy", when(12, 24, 14)),
    ]
    own += _random_own(np.random.default_rng([seed, 5]), {"c00": when(12, 19, 0), "c01": when(12, 21, 0),
                                                          "c02": when(12, 23, 0)})
    s = Scenario(
        seed, hosts, [update, *_shared(seed), *_own(own)],
        [Effect("hostsw-1208", LIST, "leak", LIST_LEAK)],
        failing=failing,
        ticket_texts={
            "c00": ("Payments time out", ("Some card payments just time out. Most go through. We released a new "
                    "checkout page yesterday and took it back, and it did not help.")),
            "c01": ("Staff cannot sign in", ("Staff at several branches cannot sign in. Trying again sometimes works. "
                    "We changed our sign-in settings the day before, could that be it?")),
            "c02": ("Nightly copy ran late", ("Last night's copy of our records was still running at the start of the "
                    "morning shift. We had just added one table to it.")),
        },
        # how long support would take to see each failure and to end it, if it happened
        detect_minutes={"c00": 25, "c01": 40, "c02": 190, "c03": 20, "c04": 30, "c05": 45, "c06": 35, "c07": 30,
                        "c08": 50},
        resolve_hours={"c00": 5, "c01": 7, "c02": 9, "c03": 6, "c04": 5, "c05": 8, "c06": 7, "c07": 6, "c08": 6},
    )
    targets = {0: when(12, 21, 14), 1: when(12, 23, 8), 2: when(12, 26, 1), 3: when(12, 28, 14),
               4: when(12, 30, 6), 5: when(12, 31, 19), 6: when(1, 3, 12), 7: when(1, 7, 10), 8: when(1, 12, 16)}
    for i, target in targets.items():
        key = hosts[i].key
        hosts[i].rate = solve_rate(s, key, update.when[key], target)
    return s


def solve_leak(s: Scenario, key: str, measure: str, start: int, fail: int) -> float:
    """Leak size that takes this host's measure to its limit at about the given hour."""
    from .sim import traffic

    i = keys().index(key)
    healthy = simulate(Scenario(s.seed, s.hosts, [], [])).values[i, KEYS.index(measure)]
    flow = np.cumsum(traffic(s, i) * 3600)
    return float((100 - healthy[fail]) / (flow[fail] - flow[start - 1]))


def week_two() -> Scenario:
    seed = 73
    hosts = _hosts(seed, {3: 10, 4: 14, 11: 20})
    k = keys()
    failing = [k[3], k[11], k[4]]
    starts = {k[3]: when(12, 10, 11), k[11]: when(12, 7, 9), k[4]: when(12, 15, 13)}
    fails = {k[3]: when(12, 22, 9), k[11]: when(12, 24, 19), k[4]: when(12, 26, 13)}
    titles = {k[3]: "switched on detailed logging", k[11]: "released a new video player",
              k[4]: "started asking a partner on every request"}
    measures = {k[3]: "disk", k[11]: "memory", k[4]: LIST}
    own = [(c, titles[c], starts[c]) for c in failing]
    own += [(k[3], "changed its booking form", when(12, 20, 15)), (k[11], "new feature switched on", when(12, 23, 8)),
            (k[4], "configuration change", when(12, 24, 10))]
    own += _random_own(np.random.default_rng([seed, 5]), {c: starts[c] - 24 for c in failing})
    s = Scenario(
        seed, hosts, [_host_update(), *_shared(seed), *_own(own)], [],
        failing=failing,
        ticket_texts={
            k[3]: ("Bookings fail to save", "New bookings are refused with an error. Looking up old ones works."),
            k[11]: ("Videos stop mid-way", ("Viewers report videos stopping after a few minutes. Reloading helps "
                    "for a while.")),
            k[4]: ("Quotes time out", "Price quotes on our site time out for about half of the visitors."),
        },
        detect_minutes={k[3]: 20, k[11]: 55, k[4]: 30},
        resolve_hours={k[3]: 3, k[11]: 6, k[4]: 5},
    )
    for c in failing:
        s.own_effects[c] = [Effect(f"own-{c}-{starts[c]}", measures[c], "leak",
                                   solve_leak(s, c, measures[c], starts[c], fails[c]))]
    return s


KINDS = {
    "slow": "One shared cause that builds up slowly",
    "sudden": "One shared cause that hits at once",
    "separate": "Three separate causes",
    "twins": "Two changes in the same waves",
}


def random_week(kind: str, seed: int) -> tuple[Scenario, str | None]:
    """A week nobody chose by hand. Returns the scenario and the true shared cause, if there is one."""
    rng = np.random.default_rng([seed, 3, list(KINDS).index(kind)])
    k = keys()
    hosts = _hosts(seed, {})
    for h in hosts:
        h.day_noise = float(rng.uniform(0.03, 0.10))
        h.growth = float(rng.uniform(0.0, 0.02))
    order = [k[i] for i in rng.permutation(len(k))]
    failed = order[:3]
    fail_at = {c: int(rng.integers(NOW_HOUR - 7 * 24, NOW_HOUR - 10)) for c in failed}
    s = Scenario(seed, hosts, [], [], failing=failed,
                 ticket_texts={c: ("Something fails", "made-up ticket") for c in failed},
                 detect_minutes={c: int(rng.integers(10, 200)) for c in failed},
                 resolve_hours={c: int(rng.integers(3, 10)) for c in failed})
    truth = None
    cause_measure = str(rng.choice([LIST, LIST, "memory", "disk", "open_files"]))
    recipients: list[str] = []
    effect_later: list[tuple[str, int]] = []
    if kind != "separate":
        sudden = kind == "sudden" or (kind == "twins" and rng.random() < 0.4)
        count = int(rng.integers(6, 13))
        recipients = order[:count]
        waves = int(rng.integers(1, 3 if sudden else 4))
        first = int(rng.integers(NOW_HOUR - 10 * 24, NOW_HOUR - 8 * 24)) if sudden else \
            int(rng.integers(NOW_HOUR - 24 * 24, NOW_HOUR - 16 * 24))
        gap = int(rng.integers(1, 3) if sudden else rng.integers(2, 5)) * 24
        spread = [i % waves for i in range(count)]
        rng.shuffle(spread)
        timing = {c: first + gap * w for c, w in zip(recipients, spread)}
        for c in failed:
            fail_at[c] = max(fail_at[c], timing[c] + (3 if sudden else 6 * 24))
        truth = "update-x"
        s.rollouts.append(Rollout(truth, "Host software update", "service team", timing))
        if kind == "twins":
            s.rollouts.append(Rollout("update-y", "Network driver update", "service team", dict(timing)))
        if sudden:
            base = simulate(Scenario(seed, hosts, [], [])).values
            sizes = []
            for c in recipients:
                i = k.index(c)
                level = base[i, KEYS.index(cause_measure), timing[c]:NOW_HOUR].max()
                size = 103 - level + rng.uniform(0, 5) if c in failed else min(rng.uniform(10, 25), 90 - level)
                sizes.append((c, float(max(size, 6.0))))
            s.effects.append(Effect(truth, cause_measure, "jump", per_host=tuple(sizes)))
        else:
            targets = {c: fail_at[c] if c in failed else int(rng.integers(NOW_HOUR + 8, NOW_HOUR + 20 * 24))
                       for c in recipients}
            if cause_measure == LIST:
                s.effects.append(Effect(truth, LIST, "leak", LIST_LEAK))
                for c in recipients:
                    hosts[k.index(c)].rate = solve_rate(s, c, timing[c], targets[c])
            else:
                effect_later = [(c, targets[c]) for c in recipients]
        if effect_later:
            # one update, one leak share, but hosts differ in how much each connection costs them
            for c, target in effect_later:
                size = solve_leak(s, c, cause_measure, timing[c], target)
                s.own_effects.setdefault(c, []).append(Effect(truth, cause_measure, "leak", size))

    own: list[tuple[str, str, int]] = []
    if kind == "separate":
        for c in failed:
            start = int(rng.integers(NOW_HOUR - 24 * 24, fail_at[c] - 3 * 24))
            own.append((c, "its own change with a fault", start))
            if rng.random() < 0.15:
                s.silent[c] = fail_at[c]
                continue
            measure = str(rng.choice([LIST, "memory", "disk", "open_files", "cpu"]))
            s.own_effects[c] = [Effect(f"own-{c}-{start}", measure, "leak",
                                       solve_leak(s, c, measure, start, fail_at[c]))]
    for c in failed:
        if rng.random() < (0.3 if kind == "sudden" else 0.8):
            own.append((c, str(rng.choice(OWN_TITLES)), fail_at[c] - int(rng.integers(2, 60))))
    own += _random_own(rng, {c: NOW_HOUR - 10 * 24 for c in failed})
    s.rollouts += _own(own)
    for n in range(int(rng.integers(3, 6))):
        size = 24 if rng.random() < 0.15 else int(rng.integers(4, 15))
        group = [k[i] for i in rng.permutation(len(k))][:size]
        if rng.random() < 0.35:
            group = list(dict.fromkeys(failed + group))[:max(size, 3)]
        first = int(rng.integers(NOW_HOUR - 28 * 24, NOW_HOUR - 8 * 24))
        waves = int(rng.integers(1, 4))
        s.rollouts.append(Rollout(f"shared-{n}", "Other update", "service team",
                                  {c: first + 72 * int(rng.integers(0, waves)) for c in group}))
    # ticket hours must exist for every failed customer
    world = simulate(s)
    for c in failed:
        if c not in s.silent and not any(h < NOW_HOUR for h in world.fail_hours[c]):
            s.silent[c] = fail_at[c]
    return s, truth
