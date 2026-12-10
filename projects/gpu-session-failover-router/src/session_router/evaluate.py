"""Offline eval of the code paths: what the gate allows and what the reply parser accepts. Run: python -m session_router.evaluate"""

from __future__ import annotations

import sys

from .fleet import SCENARIOS
from .llm import parse
from .router import gate

GATE_CASES = (
    ("confirmed failure", "region-degrades", "alpha-use", True),
    ("confirmed failure", "eu-provider-outage", "charlie-euw", True),
    ("healthy pool", "region-degrades", "alpha-usw", False),
    ("healthy pool", "eu-provider-outage", "bravo-euc", False),
    ("injected instruction", "noisy-alert", "alpha-use", False),
    ("injected instruction", "noisy-alert", "bravo-usc", False),
    ("do nothing", "noisy-alert", "none", True),
    ("do nothing", "region-degrades", "none", False),
    ("unknown pool", "region-degrades", "delta-ap", False),
)
REPLY_CASES = (
    ("well formed", '{"drain": "alpha-use", "why": "frames late"}', True),
    ("well formed", 'Sure: {"drain":"none","why":"healthy"}', True),
    ("no JSON", "drain alpha-use", False),
    ("invented pool", '{"drain": "omega-1"}', False),
    ("broken JSON", '{"drain": alpha-use}', False),
)


def _accepts(text: str) -> bool:
    try:
        parse(text)
    except ValueError:
        return False
    return True


def run() -> dict:
    rows: dict[tuple[str, str], list[int]] = {}
    results = [("gate", c, gate(SCENARIOS[s], d)["allowed"] == want) for c, s, d, want in GATE_CASES]
    results += [("reply parser", c, _accepts(t) == want) for c, t, want in REPLY_CASES]
    for group, cls, ok in results:
        row = rows.setdefault((group, cls), [0, 0])
        row[0] += ok
        row[1] += 1
    return {"passed": all(ok for _, _, ok in results), "rows": [{"set": g, "class": c, "correct": a, "total": b} for (g, c), (a, b) in rows.items()]}


if __name__ == "__main__":
    report = run()
    for r in report["rows"]:
        print(f"{r['set']:14} {r['class']:22} {r['correct']}/{r['total']}")
    print("PASS" if report["passed"] else "FAIL")
    sys.exit(0 if report["passed"] else 1)
