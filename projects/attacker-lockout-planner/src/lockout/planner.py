"""Proposes a plan: start with each step that could help, in a safe order, and take out the costly ones first
for as long as the attacker stays locked out."""
import time

from . import actions, sim

SECONDS = 8.0

ORDER = ("capture", "cut", "stop", "denyuser", "deny", "untrust", "keysoff", "revoke", "rotate", "unassign", "disable", "wait")
# For an attacker who may start servers or open the network again: identities first.
IDENTITIES_FIRST = ("capture", "denyuser", "deny", "untrust", "keysoff", "cut", "stop", *ORDER[7:])


def cost(act: dict) -> int:
    if act["verb"] == "wait":
        return 1000 + act["minutes"]
    return 1 + sum(100 if b["minutes"] is None else b["minutes"] for b in act["breaks"])


def lifted(act: dict, keep: list[str]) -> bool:
    return any(b["service"] in keep and b["minutes"] is None for b in act["breaks"])


def propose(c: sim.Case, keep: list[str]) -> dict:
    offered = actions.catalogue(c)
    acts = sorted((a for a in offered.values() if a["verb"] in ORDER), key=lambda a: ORDER.index(a["verb"]))
    plan = [a["id"] for a in acts if not lifted(a, keep)]
    stop = time.monotonic() + SECONDS
    if not works(c, offered, plan, stop):
        plan.sort(key=lambda p: IDENTITIES_FIRST.index(offered[p]["verb"]))
    if not works(c, offered, plan, stop):
        rest = sim.run(c, plan)
        left = [r for r in rest["rows"] if r["cells"][-1]["held"]]
        need = sorted({a["label"] for a in acts if lifted(a, keep) and a["aims"] in {r["id"] for r in left}})
        names = " and ".join(keep)
        return {"plan": None, "why": (f"No plan keeps {names} running: the attacker uses the same access. "
                                      "Locking the attacker out takes steps that stop it, such as: "
                                      f"{'; '.join(need)}.") if keep and need else
                "The steps this page knows do not close each way in."}
    for a in sorted(acts, key=lambda a: -cost(a)):
        if a["verb"] != "capture" and a["id"] in plan:
            shorter = [p for p in plan if p != a["id"]]
            if works(c, offered, shorter, stop):
                plan = shorter
    touched = {p.split(":", 1)[1] for p in plan if p.startswith(("stop:", "cut:"))}
    plan = [p for p in plan if not p.startswith("capture:") or p.split(":", 1)[1] in touched]
    return {"plan": plan, "why": ""}


def works(c: sim.Case, offered: dict, plan: list[str], stop: float) -> bool:
    w = sim.World(c)
    for p in plan:
        if time.monotonic() > stop:
            raise sim.InputError("This export is too large to propose a plan for in time. Send only the part around the leaked "
                                 "key, or build the plan by hand.")
        w.apply(offered[p])
    return not w.live()
