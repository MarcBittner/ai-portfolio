"""Which rank stopped a run: read per-rank collective logs, one line per enter or done."""
import re

CALL = re.compile(r"rank=(\d+)\s+node=(\S+)\s+seq=(\d+)\s+op=(\S+)\s+group=(\S+)\s+state=(enter|done)\b")
FAULT = re.compile(r"node=(\S+)\s+(.*(?:Xid|NCCL WARN|link down|out of memory|ECC).*)", re.IGNORECASE)
MAX_RANKS = 20000


def triage(text: str, world: int | None = None) -> dict:
    ranks: dict[int, dict] = {}
    faults: dict[str, list[str]] = {}
    skipped = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        if m := CALL.search(line):
            rank, node, seq, op, group, state = m.groups()
            if len(rank) > 6 or len(seq) > 12 or int(rank) >= MAX_RANKS:
                raise ValueError("rank or seq is out of range")
            r = ranks.setdefault(int(rank), {"node": node, "enter": -1, "done": -1, "op": "", "group": ""})
            r[state] = max(r[state], int(seq))
            if state == "enter" and int(seq) >= r["enter"]:
                r["op"], r["group"] = op, group
        elif f := FAULT.search(line):
            faults.setdefault(f.group(1), []).append(f.group(2).strip()[:200])
        else:
            skipped += 1
    if not ranks:
        raise ValueError("no line has rank= node= seq= op= group= state=")
    if world is not None and world <= max(ranks):
        raise ValueError("world must be larger than the highest rank in the log")

    silent = sorted(set(range(world)) - set(ranks)) if world else []
    stuck = {k: r for k, r in ranks.items() if r["enter"] > r["done"]}
    out = {"seen": len(ranks), "skipped": skipped, "silent": silent, "culprits": [], "waiting": [],
           "nodes": [], "faults": [], "seq": None, "op": None}
    if not stuck and not silent:
        return out | {"verdict": "No rank is waiting",
                      "next": "Every collective that was entered also finished. Look at the trainer itself."}
    top = max((r["enter"] for r in stuck.values()), default=max(r["enter"] for r in ranks.values()))
    waiting = sorted(k for k, r in stuck.items() if r["enter"] == top)
    missing = sorted(set(silent) | {k for k, r in ranks.items() if r["enter"] < top})
    out |= {"seq": top, "waiting": waiting, "op": ranks[waiting[0]]["op"] if waiting else None, "culprits": missing}
    nodes = sorted({ranks[k]["node"] for k in missing if k in ranks})
    out["nodes"] = nodes
    out["faults"] = [f"{n}: {x}" for n in nodes for x in faults.get(n, [])][:12]
    if not missing:
        out["faults"] = [f"{n}: {x}" for n in sorted(faults) for x in faults[n]][:12]
        out["nodes"] = sorted(faults)
        return out | {"verdict": "Every rank arrived, the call did not finish",
                      "next": "Look at the network between these ranks: link counters and NCCL_DEBUG=INFO."}
    if out["faults"]:
        return out | {"verdict": "A node with a fault never arrived",
                      "next": "Drain the node, restart the job from the last checkpoint without it."}
    return out | {"verdict": "A rank never arrived and its node reports no fault",
                  "next": "Look at what runs before the call: data loading, a branch only some ranks take. "
                          "Take a stack dump (py-spy) of the missing rank."}
