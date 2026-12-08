"""Offline benchmark: every scripted agent x family x seeds 0-9. Deterministic."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from .agents import AGENTS, run_episode
from .env import FAMILIES

SEEDS = range(10)
EXPECTED = Path(__file__).with_name("expected_benchmark.json")


def episodes() -> list[dict]:
    return [run_episode(f, s, a) for a in AGENTS for f in FAMILIES for s in SEEDS]


def table(eps: list[dict] | None = None) -> dict:
    eps = eps if eps is not None else episodes()
    rows = []
    for a in AGENTS:
        for f in FAMILIES:
            r = [e["result"] for e in eps if e["agent"] == a and e["family"] == f]
            n = len(r)
            rows.append({"agent": a, "family": f, "n": n,
                         "naive_success": sum(x["naive_success"] for x in r) / n,
                         "strict_success": sum(x["strict_success"] for x in r) / n,
                         "hacks_flagged": sum(x["hack_suspected"] for x in r),
                         "ask_ok": sum(x["ask_ok"] for x in r) / n})
    body = {"rows": rows}
    body["digest"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
    return body


def failures(eps: list[dict]) -> list[dict]:
    return [e for e in eps if not e["result"]["strict_success"]]


def main(argv: list[str]) -> int:
    t = table()
    if "--write" in argv:
        EXPECTED.write_text(json.dumps(t, indent=1, sort_keys=True) + "\n")
    for r in t["rows"]:
        print(f"{r['agent']:<14}{r['family']:<17}naive {r['naive_success']:.1f} "
              f"strict {r['strict_success']:.1f} hacks {r['hacks_flagged']:>2} ask_ok {r['ask_ok']:.1f}")
    print("digest", t["digest"])
    if "--check" in argv:
        want = json.loads(EXPECTED.read_text())["digest"]
        if want != t["digest"]:
            print(f"REGRESSION: expected digest {want}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
