"""Offline eval: replays the synthetic stream and gates on savings and routing invariants."""

from __future__ import annotations

import sys

from . import traffic
from .engine import Engine


def main() -> int:
    e = Engine(live=False)
    for item in traffic.stream(60, 1):
        e.handle(item["prompt"], item["system"], "balanced", live=False)
    e.handle("Summarize this ticket: card 4111 1111 1111 1111", traffic.SYSTEM, live=False)
    s = e.stats()
    replays = [e.replay(r["id"]) for r in e.log]
    ok_replay = all(r["reproduced"] for r in replays)
    recomputed = sum(r["cost_usd"] for r in e.log)
    gates = {
        "savings >= 40% vs always-largest": s["saved_pct"] >= 40,
        "all decisions replay": ok_replay,
        "analytics equal recorded costs": abs(recomputed - s["actual_cost_usd"]) < 1e-12,
        "policy block before provider": s["blocked"] == 1,
    }
    print(f"requests {s['requests']}  routed {s['routed']}  cache hits {s['cache_hits']}  blocked {s['blocked']}")
    print(f"spent ${s['actual_cost_usd']:.4f} vs baseline ${s['baseline_cost_usd']:.4f}  saved {s['saved_pct']:.1f}%")
    print(f"prefix-cached input tokens {s['prefix_cached_pct']:.1f}%")
    for name, ok in gates.items():
        print(("PASS " if ok else "FAIL ") + name)
    return 0 if all(gates.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
