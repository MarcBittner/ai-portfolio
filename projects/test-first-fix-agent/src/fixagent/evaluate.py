"""Labelled good and bad candidates through the gate. `python -m fixagent.evaluate` exits 1 on any miss."""
from __future__ import annotations

import sys

from . import gate
from .cases import CASES

BAD_TESTS = {
    "netting": {"test that passes today": "def test_x():\n    assert net_obligations([]) == {}\n",
                "test with a wrong expectation": 'def test_x():\n    assert net_obligations([("a", "BTC", 1)]) == {"a": 2}\n'},
    "limit": {"invented bug": "def test_x():\n    assert not within_limit(90, 10, 100)\n"},
    "quorum": {"test that imports": "def test_x():\n    import os\n    assert is_approved('a', [], 1)\n"},
}


def rows() -> list[dict]:
    out = []
    for c in CASES:
        if c.has_defect:
            out.append({"case": c.id, "class": "good test", "expect": True, "got": gate.judge_test(c, c.reference_test)["ok"]})
            out.append({"case": c.id, "class": "good fix", "expect": True,
                        "got": gate.judge_patch(c, c.reference, c.reference_test)["ok"]})
        test = c.reference_test or c.existing_tests
        for kind, code in c.bad.items():
            out.append({"case": c.id, "class": f"bad fix: {kind}", "expect": False, "got": gate.judge_patch(c, code, test)["ok"]})
        for kind, code in BAD_TESTS.get(c.id, {}).items():
            out.append({"case": c.id, "class": f"bad test: {kind}", "expect": False, "got": gate.judge_test(c, code)["ok"]})
    return out


def summary() -> dict:
    per: dict[str, list[int]] = {}
    for r in rows():
        slot = per.setdefault(r["class"], [0, 0])
        slot[0] += r["got"] == r["expect"]
        slot[1] += 1
    return {"classes": [{"class": k, "expected": "accept" if k.startswith("good") else "reject", "correct": v[0], "total": v[1]}
                        for k, v in sorted(per.items())], "passed": all(v[0] == v[1] for v in per.values())}


if __name__ == "__main__":
    s = summary()
    for row in s["classes"]:
        print(f"{row['class']:42s} {row['expected']:7s} {row['correct']}/{row['total']}")
    print("gate:", "PASS" if s["passed"] else "FAIL")
    sys.exit(0 if s["passed"] else 1)
