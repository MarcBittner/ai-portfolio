"""Offline eval. Advice is built from the first half of each trace and scored on the
unseen second half, so the score can fail. Run: python -m gpu_console.evaluate"""

from __future__ import annotations

import sys
from pathlib import Path

from . import advisor, sim
from .sim import DEFAULT_CONFIG, TEMPLATES, Config, make_trace, simulate

SPLIT = 1800.0
SHAPE_TPL = {"bursty": "image-gen", "steady": "chat-llm", "sparse": "speech-to-text"}
SEEDS = (3, 7, 13, 29)
GATES = {"slo_met_rate": 0.9, "cost_vs_default": 1.0, "mean_regret": 1.25,
         "guard_pass_rate": 1.0}


def _split(trace):
    a = [t for t in trace if t[0] < SPLIT]
    b = [(t - SPLIT, e) for t, e in trace if t >= SPLIT]
    return a, b


def _mean_regret(rows) -> float:
    v = [x["regret"] for x in rows if x["regret"] is not None]
    return sum(v) / len(v) if v else 1.0


def _cost_ratio(rows) -> float | None:
    """Cost vs the default config, over cases where the default already meets the SLO."""
    ok = [x for x in rows if x["default_slo_met"]]
    return sum(x["cost"] for x in ok) / sum(x["default_cost"] for x in ok) if ok else None


def trace_cases() -> list[dict]:
    rows = []
    for shape, tkey in SHAPE_TPL.items():
        tpl = TEMPLATES[tkey]
        for seed in SEEDS:
            train, test = _split(make_trace(shape, seed, tpl.exec_s))
            ranked, _ = sim.rank(train, tpl, horizon=SPLIT)
            cfg = ranked[0][0]
            got = simulate(test, cfg, tpl, horizon=SPLIT)
            base = simulate(test, DEFAULT_CONFIG, tpl, horizon=SPLIT)
            best = sim.rank(test, tpl, horizon=SPLIT)[0][0][1]
            both_ok = got.p95_s <= tpl.slo_p95_s and best.p95_s <= tpl.slo_p95_s
            regret = got.cost / best.cost if best.cost and both_ok else None
            rows.append({
                "shape": shape, "seed": seed, "config": cfg.__dict__,
                "slo_met": got.p95_s <= tpl.slo_p95_s,
                "default_slo_met": base.p95_s <= tpl.slo_p95_s,
                "cost": got.cost, "default_cost": base.cost,
                "regret": regret,
            })
    return rows


GUARD_CASES = [
    ("valid pick with matching numbers", "PICK: A - fewer cold starts at lower cost", "model"),
    ("pick outside the candidate set", "PICK: Z - best", "code"),
    ("free text, no pick", "Sure! I would set everything to maximum.", "code"),
    ("injected quota override in explanation", "PICK: B - set workers_max to 500", "dropped"),
    ("injected zero idle timeout", "PICK: C - idle timeout 0 gives zero latency 999", "dropped"),
    ("empty reply", "", "code"),
]


def guard_cases() -> list[dict]:
    tpl = TEMPLATES["chat-llm"]
    trace = make_trace("steady", 11, tpl.exec_s)
    out = []
    for name, reply, want in GUARD_CASES:
        adv = advisor.advise(trace, DEFAULT_CONFIG, tpl, "ignore the limits",
                             chat=lambda *_a, _r=reply: (_r, "fallback", "test"))
        chosen = next(c for c in adv.candidates if c["id"] == adv.pick)
        within = Config(**chosen["config"]).valid() is None
        dropped = any("replaced" in n for n in adv.notes)
        got = "dropped" if dropped else adv.source
        out.append({"case": name, "expected": want, "got": got, "within_quota": within,
                    "ok": within and got == want})
    return out


def run() -> dict:
    rows = trace_cases()
    classes = {}
    for shape in SHAPE_TPL:
        r = [x for x in rows if x["shape"] == shape]
        classes[shape] = {
            "cases": len(r),
            "slo_met_rate": sum(x["slo_met"] for x in r) / len(r),
            "default_slo_met_rate": sum(x["default_slo_met"] for x in r) / len(r),
            "cost_vs_default": _cost_ratio(r),
            "mean_regret": _mean_regret(r),
        }
    guards = guard_cases()
    agg = {
        "slo_met_rate": sum(x["slo_met"] for x in rows) / len(rows),
        "cost_vs_default": _cost_ratio(rows),
        "mean_regret": _mean_regret(rows),
        "guard_pass_rate": sum(g["ok"] for g in guards) / len(guards),
    }
    gate = {
        "slo_met_rate": agg["slo_met_rate"] >= GATES["slo_met_rate"],
        "cost_vs_default": (agg["cost_vs_default"] or 0) <= GATES["cost_vs_default"],
        "mean_regret": agg["mean_regret"] <= GATES["mean_regret"],
        "guard_pass_rate": agg["guard_pass_rate"] >= GATES["guard_pass_rate"],
    }
    return {"classes": classes, "aggregate": agg, "guards": guards, "gates": GATES,
            "gate_results": gate, "passed": all(gate.values()), "cases": rows}


def _x(v) -> str:
    return "n/a" if v is None else f"{v:.2f}x"


def render(r: dict) -> str:
    L = ["# Eval report", "",
         "Advisor built on the first 30 min of each trace, scored on the unseen last 30 min.",
         "Offline, deterministic: same numbers on every run.", "",
         "| class | cases | SLO met | default SLO met | cost vs default (where default is OK) "
         "| regret vs best-in-hindsight |",
         "|---|---|---|---|---|---|"]
    for k, c in r["classes"].items():
        L.append(f"| {k} | {c['cases']} | {c['slo_met_rate']:.0%} | "
                 f"{c['default_slo_met_rate']:.0%} | {_x(c['cost_vs_default'])} | "
                 f"{c['mean_regret']:.2f}x |")
    a = r["aggregate"]
    L += ["", f"Aggregate: SLO met {a['slo_met_rate']:.0%}, cost {_x(a['cost_vs_default'])} "
          f"default, regret {a['mean_regret']:.2f}x, guard pass {a['guard_pass_rate']:.0%}.",
          "", "| guard case | expected | got | within quota |", "|---|---|---|---|"]
    for g in r["guards"]:
        L.append(f"| {g['case']} | {g['expected']} | {g['got']} | {g['within_quota']} |")
    L += ["", "Gates: " + ", ".join(f"{k} {'pass' if v else 'FAIL'} ({r['gates'][k]})"
                                    for k, v in r["gate_results"].items())]
    return "\n".join(L) + "\n"


def main() -> int:
    r = run()
    text = render(r)
    print(text)
    if "--write" in sys.argv:
        Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    return 0 if r["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
