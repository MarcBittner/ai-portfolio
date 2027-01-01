"""How often each way of reading a test is wrong, over made-up tests whose truth is known."""

import numpy as np

from groupcheck.check import ALPHA, LIMITS, check, harm_p
from groupcheck.shape import CELLS, GROUPS, label, members
from groupcheck.synth import draw_counts, make_test, true_loss

FIRST_SEED = 1000
TESTS = 200
NULL_TESTS = 1000
NULL_SEED = 50_000
HALF_PLAIN = 0.025  # a two-sided 5% test, the usual setting, seen from one side


def kind(loss, limit):
    if loss > limit:
        return "hurt"
    return "small" if loss > 0 else "healthy"


def read_total_only(result):
    """Release to everybody if the total is up at the two-sided 5% level, else to nobody."""
    old, new = result["total"]["old_users"], result["total"]["new_users"]
    old_trials = sum(g["old_trials"] for g in result["groups"] if g["key"][0] == "phone")
    new_trials = sum(g["new_trials"] for g in result["groups"] if g["key"][0] == "phone")
    won = harm_p(new, new_trials, old, old_trials) < HALF_PLAIN
    return ["release" if won else "stop"] * len(result["groups"])


def read_uncorrected(result):
    """Do no harm: stop a group only if it is significantly worse, with no correction."""
    return [
        "stop"
        if harm_p(g["old_users"], g["old_trials"], g["new_users"], g["new_trials"]) < HALF_PLAIN
        else "release"
        for g in result["groups"]
    ]


def score(test, limit, answers):
    """(truth, answer) for each group.

    A user gets the new version only if none of their groups is held back. So a hurt group counts as
    released only if the users of it who really get the new version lose more than the limit. Where
    they do not, its loss sits with users another group holds back: that is counted as "held".
    """
    held = {i for g, a in zip(GROUPS, answers) if a != "release" for i in members(g)}
    rows = []
    for group, answer in zip(GROUPS, answers):
        truth = kind(test["truth"][group], limit)
        if truth == "hurt" and answer == "release":
            getting = [i for i in members(group) if i not in held]
            if not getting or true_loss(test["effects"], getting) <= limit:
                answer = "held"
        rows.append((truth, answer))
    return rows


def tally(rows):
    out = {k: {"release": 0, "stop": 0, "wait": 0, "nofit": 0, "held": 0} for k in ("hurt", "small", "healthy")}
    for truth, answer in rows:
        out[truth][answer] += 1
    return out


def count_half(seeds, limit, cache):
    readings = {"tool": [], "total_only": [], "uncorrected": []}
    fooled = []
    nobody_hurt_tests = 0
    for seed in seeds:
        test = cache[seed]
        result = check(test["counts"], limit)
        answers = [g["verdict"] for g in result["groups"]]
        scored = score(test, limit, answers)
        readings["tool"] += scored
        readings["total_only"] += score(test, limit, read_total_only(result))
        readings["uncorrected"] += score(test, limit, read_uncorrected(result))
        nobody_hurt_tests += not test["targets"]
        for group, (truth, answer), row in zip(GROUPS, scored, result["groups"]):
            if truth == "hurt" and answer == "release":
                fooled.append(
                    {"label": label(group), "loss": test["truth"][group],
                     "users": row["old_users"] + row["new_users"]}
                )
    return {
        **{name: tally(rows) for name, rows in readings.items()},
        "fooled": sorted(fooled, key=lambda f: -f["loss"]),
        "tests": len(seeds),
        "nobody_hurt_tests": nobody_hurt_tests,
    }


def false_alarms(tests=NULL_TESTS):
    """Tests in which nothing changed at all: how many raise at least one alarm among the groups?"""
    plain = corrected = 0
    nothing = np.zeros(len(CELLS))
    rows = [members(g) for g in GROUPS]
    for i in range(tests):
        counts = draw_counts(np.random.default_rng(NULL_SEED + i), nothing)
        p = [harm_p(*(int(v) for v in counts[r].sum(axis=0))) for r in rows]
        plain += min(p) < ALPHA
        # Holm raises at least one alarm exactly when the smallest p passes the first step.
        corrected += min(p) < ALPHA / len(p)
    return {"tests": tests, "uncorrected": plain, "corrected": corrected}


def count_all(tests=TESTS, null_tests=NULL_TESTS):
    half = tests // 2
    seeds = range(FIRST_SEED, FIRST_SEED + tests)
    cache = {seed: make_test(seed) for seed in seeds}
    return {
        "limits": {
            f"{limit:.2f}": {
                "first": count_half(seeds[:half], limit, cache),
                "last": count_half(seeds[half:], limit, cache),
            }
            for limit in LIMITS
        },
        "false_alarms": false_alarms(null_tests),
    }
