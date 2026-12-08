"""Blameless postmortem draft assembled from simulator output: every statement is derived from the run."""

from __future__ import annotations

import re

from . import manifest, sim
from .lab import fault_by_id

BLAME_WORDS = re.compile(r"\b(blame|careless|negligen\w*|incompeten\w*|sloppy|fault of|should have known|irresponsible|\w+'s mistake)\b", re.I)


def blameless(text: str) -> bool:
    return not BLAME_WORDS.search(text)


def factors(r: dict, topo: dict[str, sim.Service]) -> list[str]:
    out = []
    for n, v in r["services"].items():
        if v["alive"] == 0:
            out.append(f"{n} had no healthy copy left during the fault (it ran {len(topo[n].azs)} replica(s) in {', '.join(topo[n].azs)}).")
    if r["retry_storm"]:
        for n, s in topo.items():
            for d in s.deps:
                if d.retries and not d.breaker and r["services"][d.name]["fail"] > 0.5:
                    held = d.fan * (1 + d.retries) * d.timeout_ms
                    out.append(f"{n} retried {d.name} {d.retries} times with a {d.timeout_ms:g} ms timeout and no circuit breaker, holding a worker about {held:g} ms per request.")
    sat = [n for n, v in r["services"].items() if v["util"] > 1 and v["alive"] > 0]
    if sat:
        out.append(f"Capacity ran out on {', '.join(sat)} (load above worker capacity).")
    slow = [n for n, v in r["services"].items() if v["fail"] > 0.5 and v["alive"] > 0 and not v["util"] > 1]
    if slow and not out:
        out.append(f"Calls to {', '.join(slow)} exceeded the caller's timeout.")
    return out


def draft(r: dict, topo: dict[str, sim.Service], fixes_text: list[str]) -> dict:
    f = fault_by_id(r["fault"])
    cf = factors(r, topo)
    s = r["series"]
    over = [t for t in range(sim.TIMELINE) if s["error_pct"][t] > 0.5 or s["p99_ms"][t] > sim.HYP_P99_MS]
    mins = len(over)
    timeline = [{"t": f"T+{sim.FAULT_START} min", "text": f"fault injected: {f.id}"}]
    if r["aborted_at_min"]:
        timeline.append({"t": f"T+{r['aborted_at_min']} min", "text": f"abort guard fired after {sim.GUARD_MINUTES} minutes above a {sim.PAGE_BURN:g}x burn rate; the fault was removed"})
    else:
        timeline.append({"t": f"T+{sim.FAULT_START + sim.FAULT_LEN} min", "text": "fault removed at the end of the planned window"})
    timeline.append({"t": f"T+{sim.FAULT_START + sim.FAULT_LEN + r['recovery_min']} min", "text": "signals back at baseline"})
    items = [{"type": "prevent", "text": t} for t in fixes_text]
    if not items:
        items = [{"type": "detect", "text": "Add a dedicated alert on the signal that moved first and write the manual recovery steps in the runbook"}]
    summary = (f"Experiment {r['fault']} violated the steady-state hypothesis: success fell to {100 - r['during']['error_pct']:.1f}% and p99 reached {r['during']['p99_ms']:g} ms "
               f"(limits {sim.HYP_SUCCESS * 100:g}% and {sim.HYP_P99_MS:g} ms). It spent {r['budget_spent_pct']}% of the monthly error budget with the abort guard; "
               f"{r['budget_spent_without_guard_pct']}% without it.") if not r["held"] else (
        f"Experiment {r['fault']} held the steady-state hypothesis: success stayed at {100 - r['during']['error_pct']:.1f}% and p99 at {r['during']['p99_ms']:g} ms.")
    out = {"summary": summary, "held": r["held"], "impact": {"minutes_outside_slo": mins, "budget_spent_pct": r["budget_spent_pct"]}, "timeline": timeline,
           "contributing_factors": cf, "went_well": ["The experiment ran in a bounded window with an automatic abort rule.", "The hypothesis and the experiment are in version control."],
           "action_items": items, "manifest": manifest.render(f)}
    out["blameless_checked"] = all(blameless(x) for x in [summary, *cf, *[i["text"] for i in items]])
    return out

