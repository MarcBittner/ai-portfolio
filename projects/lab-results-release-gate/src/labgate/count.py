"""What the checks and the three holding choices did over sixty past deliveries.

Run as a module to write the result next to the package, so that the page does not recount it.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import files, generator, pipeline, rules

CACHE = Path(__file__).parent / "count.json"
GRID = [rules.Limits(c, r) for c in (2.5, 3.0, 3.5, 4.0, 4.5) for r in (2.5, 3.0, 3.5, 4.0)]


def _judged(deliveries, limits):
    contracts = files.contracts()
    return [(d, {t: rules.judge(f, contracts[t], limits) for t, f in d.feeds.items()}) for d in deliveries]


def _errors(judged) -> dict:
    out = {"decisions": 0, "wrong_let_through": 0, "good_stopped": 0, "to_a_person": 0, "good_to_a_person": 0}
    for delivery, findings in judged:
        for test, found in findings.items():
            good = delivery.ledger[test] in generator.GOOD_KINDS
            out["decisions"] += 1
            out["wrong_let_through"] += not good and found.verdict == "use"
            out["good_stopped"] += good and found.verdict == "stop"
            out["to_a_person"] += found.verdict == "person"
            out["good_to_a_person"] += good and found.verdict == "person"
    return out


def calibrate(first_thirty) -> rules.Limits:
    """Fewest errors of either kind; among equals, the one that sends fewest good tests to a person."""
    def cost(limits):
        e = _errors(_judged(first_thirty, limits))
        return (e["wrong_let_through"] + e["good_stopped"], e["good_to_a_person"])

    return min(GRID, key=cost)


def _policy(judged, policy: str) -> dict:
    contracts = files.contracts()
    out = {"wrong_reached": 0, "good_held": 0, "days_waited": 0}
    for delivery, findings in judged:
        bad = frozenset(t for t, f in findings.items() if f.verdict != "use")
        held = set() if policy == "warn" or not bad else set(delivery.feeds) if policy == "whole" else bad
        for test, feed in delivery.feeds.items():
            results = sum(not r.control for r in feed.rows)
            good = delivery.ledger[test] in generator.GOOD_KINDS
            if good and test in held:
                out["good_held"] += results
            if not good and test not in held:
                out["wrong_reached"] += results
        if held:
            wait = max(contracts[t].answer_days for t in bad)
            out["days_waited"] += wait * len(pipeline.waiting(bad, policy))
    return out


def _winner(policies: dict) -> str | None:
    """A choice that is no worse than every other on every count, if there is one."""
    for key, mine in policies.items():
        if all(mine[m] <= other[m] for other in policies.values() for m in mine):
            return key
    return None


def _beaten(policies: dict) -> list[list[str]]:
    """Pairs (better, worse): the first is no worse on any count and better on at least one."""
    return [
        [a, b] for a, mine in policies.items() for b, other in policies.items()
        if all(mine[m] <= other[m] for m in mine) and any(mine[m] < other[m] for m in mine)
    ]


def count() -> dict:
    past = generator.past_deliveries()
    limits = calibrate(past[:30])
    judged = _judged(past, limits)
    fooled: dict[str, int] = {}
    for delivery, findings in judged:
        for test, found in findings.items():
            kind = delivery.ledger[test]
            if kind not in generator.GOOD_KINDS and found.verdict == "use":
                name = generator.KIND_NAMES[kind]
                fooled[name] = fooled.get(name, 0) + 1
    policies = {p: _policy(judged, p) for p in pipeline.POLICIES}
    return {
        "limits": limits.__dict__,
        "checks": {"held_out": _errors(judged[30:]), "first_thirty": _errors(judged[:30]), "all": _errors(judged)},
        "policies": policies,
        "fooled_by": dict(sorted(fooled.items(), key=lambda kv: -kv[1])),
        "winner": _winner(policies),
        "beaten": _beaten(policies),
    }


def load() -> dict:
    return json.loads(CACHE.read_text()) if CACHE.exists() else count()


if __name__ == "__main__":
    CACHE.write_text(json.dumps(count(), indent=1))
