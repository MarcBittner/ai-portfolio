"""One finished test in, three answers out for each of the twelve groups.

The statistics are statsmodels and scipy. This file holds the decision rule.
"""

import math
import warnings

import numpy as np
from scipy.stats import chisquare, norm
from statsmodels.stats.contingency_tables import StratifiedTable
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.proportion import confint_proportions_2indep, test_proportions_2indep

from groupcheck.shape import CELLS, DAYS, DIMENSIONS, GROUPS, NAMES, label, members

LIMITS = (0.05, 0.10, 0.15)
ALPHA = 0.05  # one-sided, for the search for harm and for each end of the range
POWER = 0.80
SPLIT_ALPHA = 0.001
YEAR = 364
WEAKER = 0.015  # how far under the total a group must sit before the page explains it

SHORT = {
    "iphone": "iPhone",
    "android": "Android",
    "tablet": "tablets",
    "en": "English",
    "es": "Spanish",
    "de": "German",
    "fr": "French",
    "advert": "people who came by advert",
    "friend": "people who came by a friend",
    "search": "people who came by search",
    "current": "the current app version",
    "older": "the older app version",
}
PEOPLE = {
    "iphone": "iPhone users",
    "android": "Android users",
    "tablet": "tablet users",
    "en": "English speakers",
    "es": "Spanish speakers",
    "de": "German speakers",
    "fr": "French speakers",
    "advert": "people who came by advert",
    "friend": "people who came by a friend",
    "search": "people who came by search",
    "current": "people on the current app version",
    "older": "people on the older app version",
}
WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]


def users_needed(rate, limit):
    """Users in each version to rule out a loss of `limit`, if in truth nothing changed."""
    z = norm.ppf(1 - ALPHA) + norm.ppf(POWER)
    return float(z**2 * 2 * (1 - rate) / rate / math.log(1 - limit) ** 2)


def verdict(p_harm, low, limit):
    """`p_harm` is already corrected for the number of groups. Harm wins over cleared."""
    if p_harm < ALPHA:
        return "stop"
    # The bound is a computed number; a loss of exactly the limit counts as ruled out.
    if low is not None and low >= -limit - 1e-12:
        return "release"
    return "wait"


def split_fits(old, new):
    if old + new == 0:
        return True
    return bool(chisquare([old, new]).pvalue >= SPLIT_ALPHA)


def change_and_range(old, old_trials, new, new_trials):
    """Change of the trial rate, new against old, with its range. None if it has no meaning."""
    if not (old and new and old_trials):
        return None, None, None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        low, high = confint_proportions_2indep(
            new_trials, new, old_trials, old, compare="ratio", method="score", alpha=2 * ALPHA
        )
    change = (new_trials / new) / (old_trials / old) - 1
    low, high = float(low) - 1, float(high) - 1
    if not all(map(math.isfinite, (low, high))):
        return None, None, None
    return change, low, high


def harm_p(old, old_trials, new, new_trials):
    if not (old and new and old_trials):
        return 1.0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        p = test_proportions_2indep(
            new_trials, new, old_trials, old, compare="ratio", method="score",
            value=1, alternative="smaller",
        ).pvalue
    return float(p) if math.isfinite(p) else 1.0


def pooled_without(counts, group, other):
    """`group` without the people of `other`, compared inside each value of `other`'s dimension.

    Cochran-Mantel-Haenszel. Returns the pooled change, whether a loss shows, and the summed counts.
    """
    position = NAMES.index(other[0])
    tables, total = [], np.zeros(4, dtype=int)
    for value in DIMENSIONS[other[0]]:
        if value == other[1]:
            continue
        rows = [i for i in members(group) if CELLS[i][position] == value]
        old, old_trials, new, new_trials = counts[rows].sum(axis=0)
        if old and new and old_trials + new_trials:
            total += (old, old_trials, new, new_trials)
            tables.append(np.array([[new_trials, new - new_trials], [old_trials, old - old_trials]]))
    if not tables:
        return None, False, total
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        table = StratifiedTable(tables)
        ratio = float(table.riskratio_pooled)
        p = float(table.test_null_odds().pvalue)
    loss = math.isfinite(p) and ratio < 1 and p / 2 < ALPHA
    return (ratio - 1 if math.isfinite(ratio) else None), loss, total


def _days(group, limit, days):
    """(whole weeks of testing this group needs, whole weeks still missing); None if unknown."""
    users = group["old_users"] + group["new_users"]
    trials = group["old_trials"] + group["new_trials"]
    if not 0 < trials < users:
        return None, None
    need = users_needed(trials / users, limit)
    per_day = users / 2 / days
    run = math.ceil(need / per_day / 7) * 7
    more = math.ceil(max(need - users / 2, 0) / per_day / 7) * 7
    return run, max(more, 7)


def _answer(group):
    if group["verdict"] == "release":
        return "Release"
    if group["verdict"] == "stop":
        return "Stop here"
    if group["verdict"] == "nofit":
        return "No answer: counts do not fit"
    more = group["days_more"]
    if more is None:
        return "Cannot tell yet, too few trials to say how long"
    if more > YEAR:
        return "Cannot tell yet, more than a year"
    return f"Cannot tell yet, {more} more days"


def _explain(counts, groups, total_change):
    """Where two groups share their people, name the one that carries the loss."""
    notes = []
    everyone = counts[:, [0, 2]].sum()

    def shared(a, b):
        rows = sorted(set(members(a)) & set(members(b)))
        return counts[rows][:, [0, 2]].sum()

    harmed = sorted((g for g in groups if g["verdict"] == "stop"), key=lambda g: g["p"])
    for i, first in enumerate(harmed):
        for second in harmed[i + 1 :]:
            a, b = tuple(first["key"]), tuple(second["key"])
            if a[0] == b[0] or first["explained"] or second["explained"] or not shared(a, b):
                continue
            a_alone = pooled_without(counts, a, b)[1]
            b_alone = pooled_without(counts, b, a)[1]
            if not a_alone and not b_alone:
                notes.append(
                    f"{label(a)} and {label(b)} are largely the same people and their losses "
                    "cannot be told apart, so both are stopped."
                )
            elif a_alone != b_alone:
                carrier, other = (first, second) if a_alone else (second, first)
                other["explained"] = list(carrier["key"])

    for group in groups:
        if group["verdict"] == "release" and total_change is not None and group["change"] is not None:
            for carrier in harmed:
                a, b = tuple(carrier["key"]), tuple(group["key"])
                if carrier["explained"] or a[0] == b[0] or group["explained"]:
                    continue
                inside = shared(a, b) / counts[members(a)][:, [0, 2]].sum()
                overall = counts[members(b)][:, [0, 2]].sum() / everyone
                rest = pooled_without(counts, b, a)[0]
                if (
                    inside >= 0.5
                    and inside > 1.3 * overall
                    and group["change"] < total_change - WEAKER
                    and rest is not None
                    and rest >= total_change - WEAKER
                ):
                    group["explained"] = list(a)
    for group in groups:
        if group["explained"]:
            a, b = tuple(group["explained"]), tuple(group["key"])
            tail = "use it" if b[0] == "phone" else "are in it"
            note = f"{label(b)} looks weaker only because most {PEOPLE[a[1]]} {tail}."
            notes.append(note)
            group["note"] = note
    return notes


def _names(groups):
    names = [SHORT[g["key"][1]] for g in groups]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _headline(groups):
    by = {v: [g for g in groups if g["verdict"] == v] for v in ("release", "stop", "wait", "nofit")}
    n = len(by["release"])
    if n == len(groups):
        return "Release to all twelve groups."
    parts = [f"Release to {WORDS[n]} group{'' if n == 1 else 's'}."]
    if by["stop"]:
        parts.append(f"Stop for {_names(by['stop'])}.")
    if by["wait"]:
        days = [g["days_more"] for g in by["wait"]]
        if any(d is None or d > YEAR for d in days):
            when = "more time than a test can take"
        else:
            when = f"{'up to ' if len(set(days)) > 1 else ''}{max(days)} more days"
        parts.append(f"Keep testing for {_names(by['wait'])}: {when}.")
    if by["nofit"]:
        parts.append(f"Counts do not fit for {_names(by['nofit'])}: look for the cause.")
    return " ".join(parts)


def check(counts, limit, days=DAYS):
    """`counts` has one row per cell: old users, old trials, new users, new trials."""
    counts = np.asarray(counts, dtype=int)
    old, old_trials, new, new_trials = (int(v) for v in counts.sum(axis=0))
    fits = split_fits(old, new)
    change, low, high = change_and_range(old, old_trials, new, new_trials) if fits else (None,) * 3
    total = {
        "old_users": old,
        "new_users": new,
        "old_rate": old_trials / old if old else None,
        "new_rate": new_trials / new if new else None,
        "change": change,
        "low": low,
        "high": high,
        "split_ok": fits,
    }

    groups = []
    for key in GROUPS:
        row = dict(
            zip(
                ("old_users", "old_trials", "new_users", "new_trials"),
                (int(v) for v in counts[members(key)].sum(axis=0)),
            )
        )
        values = (row["old_users"], row["old_trials"], row["new_users"], row["new_trials"])
        group = {"key": list(key), "label": label(key), **row, "explained": None, "note": "",
                 "change": None, "low": None, "high": None, "run_days": None, "days_more": None,
                 "p": 1.0, "verdict": "nofit"}
        if fits and split_fits(row["old_users"], row["new_users"]):
            group["change"], group["low"], group["high"] = change_and_range(*values)
            group["p"] = harm_p(*values)
            group["verdict"] = "wait"
            group["run_days"], group["days_more"] = _days(group, limit, days)
        else:
            group["note"] = "The counts do not fit, look for the cause. No answer for this group."
        groups.append(group)

    answered = [g for g in groups if g["verdict"] != "nofit"]
    if answered:
        adjusted = multipletests([g["p"] for g in answered], alpha=ALPHA, method="holm")[1]
        for group, p in zip(answered, adjusted):
            group["p"] = float(p)
            group["verdict"] = verdict(group["p"], group["low"], limit)
            if group["verdict"] == "stop" and group["low"] is not None and group["low"] >= -limit:
                group["note"] = (
                    "The loss is shown, and it is within the agreed limit. A shown loss still stops."
                )

    notes = _explain(counts, answered, change)
    for group in answered:
        if group["explained"] and group["verdict"] == "stop":
            rest = pooled_without(counts, tuple(group["key"]), tuple(group["explained"]))[2]
            group["verdict"] = verdict(1.0, change_and_range(*(int(v) for v in rest))[1], limit)
    for group in groups:
        if group["verdict"] != "wait":
            group["days_more"] = None
        group["answer"] = _answer(group)

    runs = [g["run_days"] for g in answered]
    return {
        "limit": limit,
        "total": total,
        "groups": groups,
        "notes": notes,
        "headline": _headline(groups)
        if fits
        else "The counts of the two versions do not fit. Look for the cause before any answer.",
        "run_days": max(runs) if runs and all(r is not None for r in runs) else None,
    }
