"""Offline eval: the plan the code tuner picks must pass every scenario; the Erlang model must stay within one host of the simulator; the memo check must reject planted errors."""
import sys

from devicefleet import capacity, sim


def main() -> int:
    fails = []
    print(f"{'scenario':10} {'default':8} {'default $/h':>11} {'tuned':6} {'tuned $/h':>9}")
    for sc in sim.SCENARIOS:
        base, t = sim.run(sc, sim.DEFAULT), capacity.tune(sc)
        ok = t["found"] and t["result"]["pass"]
        print(f"{sc:10} {'pass' if base['pass'] else 'FAIL':8} {base['cost_h']:>11} {'pass' if ok else 'FAIL':6} {t['result']['cost_h'] if t['found'] else '-':>9}")
        if not ok:
            fails.append(f"no passing plan for {sc}")
    if not sim.run("steady", sim.DEFAULT)["pass"]:
        fails.append("default plan must pass the steady day")
    print("\nErlang model vs simulator (hosts needed):")
    for r in capacity.model_vs_sim():
        gap = None if r["sim_hosts"] is None else r["sim_hosts"] - r["erlang_hosts"]
        print(f"  {r['scenario']:7} {r['pool']:12} erlang {r['erlang_hosts']:>3}  sim {r['sim_hosts']}")
        if gap is None or not 0 <= gap <= 1:
            fails.append(f"model gap {gap} for {r['pool']} {r['scenario']}")
    fs = capacity.findings("launch", 25)
    good = capacity.verify_memo(capacity.offline_memo(fs), fs)["valid"]
    bad = [capacity.verify_memo(t, fs)["valid"] for t in ("1. Order 99 hosts now [F1]", "1. Order hosts now [F42]", "1. Order hosts now")]
    print(f"\nmemo check: honest memo accepted={good}, planted errors rejected={[not b for b in bad]}")
    if not good or any(bad):
        fails.append("memo check wrong")
    print("\nREGRESSION GATE:", "FAIL " + "; ".join(fails) if fails else "pass")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
