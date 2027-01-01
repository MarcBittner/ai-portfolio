"""Made-up tests. The truth about who was hurt is written here, before anything checks it."""

import numpy as np

from groupcheck.shape import CELLS, DAYS, GROUPS, USERS, members

LANGUAGE = {"en": 0.72, "es": 0.10, "de": 0.09, "fr": 0.09}
PHONE = {"iphone": 0.585, "android": 0.380, "tablet": 0.035}
PHONE_SPANISH = {"iphone": 0.185, "android": 0.790, "tablet": 0.025}
SOURCE = {"advert": 0.50, "friend": 0.15, "search": 0.35}
APP_AGE = {"current": 0.75, "older": 0.25}
BASE_RATE = 0.08
RATE_FACTOR = {"iphone": 1.08, "android": 0.90, "friend": 1.18, "advert": 0.92, "older": 0.90}


def cell_shares():
    shares = []
    for phone, language, source, age in CELLS:
        phones = PHONE_SPANISH if language == "es" else PHONE
        shares.append(LANGUAGE[language] * phones[phone] * SOURCE[source] * APP_AGE[age])
    shares = np.array(shares)
    return shares / shares.sum()


def cell_rates():
    return np.array(
        [BASE_RATE * np.prod([RATE_FACTOR.get(v, 1.0) for v in cell]) for cell in CELLS]
    )


def true_loss(effects, cells):
    """The share of trials the users of these cells really lose (negative is a gain)."""
    weight = (cell_shares() * cell_rates())[cells]
    return float(-(weight * effects[cells]).sum() / weight.sum())


def true_losses(effects):
    return {group: true_loss(effects, members(group)) for group in GROUPS}


def draw_counts(rng, effects, users=USERS):
    """Counts per cell: rows are (old users, old trials, new users, new trials)."""
    people = rng.multinomial(users, cell_shares())
    old = rng.binomial(people, 0.5)
    new = people - old
    rates = cell_rates()
    return np.column_stack(
        [old, rng.binomial(old, rates), new, rng.binomial(new, np.clip(rates * (1 + effects), 0, 1))]
    )


def make_test(seed):
    """One test of the same shape as the prepared one, with its truth.

    About half hurt nobody. The others hurt one group, or two groups that share users.
    """
    rng = np.random.default_rng(seed)
    lift = rng.uniform(0.02, 0.07)
    effects = np.full(len(CELLS), lift)
    targets = []
    if rng.random() < 0.5:
        first = GROUPS[rng.integers(len(GROUPS))]
        targets.append((first, rng.uniform(0.03, 0.25)))
        if rng.random() < 0.3:
            others = [g for g in GROUPS if g[0] != first[0]]
            targets.append((others[rng.integers(len(others))], rng.uniform(0.03, 0.25)))
        worst = np.zeros(len(CELLS))
        for group, loss in targets:
            m = members(group)
            worst[m] = np.maximum(worst[m], loss)
        effects = np.where(worst > 0, -worst, effects)
    return {
        "counts": draw_counts(rng, effects),
        "truth": true_losses(effects),
        "effects": effects,
        "targets": targets,
        "days": DAYS,
    }


def prepared_events(seed):
    """The one test on the page, as raw app events: one array per column.

    Written truth: a gain of 7% for most; none on the older app version; 2% on tablets;
    for friends 16% in the first week and 4% after; a loss of 11% for Spanish speakers.
    Some users open the app twice, and some change language after their first opening.
    """
    rng = np.random.default_rng(seed)
    n = USERS
    cell = rng.choice(len(CELLS), size=n, p=cell_shares())
    phone, language, source, age = (np.array([c[i] for c in CELLS])[cell] for i in range(4))
    day_weight = np.array([1.25 if d % 7 >= 5 else 1.0 for d in range(DAYS)])
    day = rng.choice(DAYS, size=n, p=day_weight / day_weight.sum())
    version = rng.choice(np.array(["old", "new"]), size=n)

    effect = np.full(n, 0.07)
    effect[age == "older"] = 0.0
    effect[phone == "tablet"] = 0.02
    friend = source == "friend"
    effect[friend] = np.where(day[friend] < 7, 0.16, 0.04)
    effect[language == "es"] = -0.11
    rate = cell_rates()[cell] * np.where(day % 7 >= 5, 0.93, 1.0) * np.where(version == "new", 1 + effect, 1)
    trial = rng.random(n) < rate

    user = np.arange(n)
    opened = day * 86_400 + rng.integers(0, 86_000, size=n)
    spoken = np.where(rng.random(n) < 0.01, np.where(language == "en", "es", "en"), language)
    again = rng.choice(n, size=n // 200, replace=False)
    late = rng.random(n) < 0.004
    trial_after = np.where(trial, rng.integers(60, 6 * 86_400, size=n), rng.integers(8, 20, size=n) * 86_400)
    has_trial = trial | late

    def block(event, who, seconds, spoken_then):
        return {
            "user_id": user[who],
            "event": np.full(len(who), event),
            "seconds": seconds,
            "phone": phone[who],
            "language": spoken_then[who],
            "source": source[who],
            "app_age": age[who],
            "version": version[who],
        }

    everyone = user
    blocks = [
        block("first_open", everyone, opened, language),
        block("version_shown", everyone, opened + 20, language),
        block("first_open", again, opened[again] + 3 * 86_400, spoken),
        block("trial_started", user[has_trial], (opened + trial_after)[has_trial], spoken),
    ]
    return {key: np.concatenate([b[key] for b in blocks]) for key in blocks[0]}
