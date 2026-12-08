"""Offline eval: hand-written expectations, shared with no code path of the thing they score."""

import random
import sys
from functools import lru_cache

from lifecycle import agent, gate
from lifecycle import world as W

T = "team-research"

# (request, intent, cluster, proposal state or None) - written by hand, not derived from the parser
AGENT_CASES = [
    ("upgrade agents-dev to 1.31", "upgrade", "agents-dev", "pending"),
    ("bump agents-prod to 1.31", "upgrade", "agents-prod", "pending"),
    ("upgrade the dev cluster to 1.31", "upgrade", "agents-dev", "pending"),
    ("scale agents-prod builders to 5", "scale", "agents-prod", "pending"),
    ("add 2 nodes to agents-dev workers", "scale", "agents-dev", "pending"),
    ("decommission agents-dev", "delete", "agents-dev", "pending"),
    ("why is agents-prod stuck", "status", "agents-prod", None),
    ("upgrade agents-prod to 1.33", "upgrade", "agents-prod", "refused"),
    ("upgrade agents-prod to 1.32", "upgrade", "agents-prod", "refused"),
    ("scale agents-prod builders to 1", "scale", "agents-prod", "refused"),
    ("fix the prod cluster", None, None, None),
    ("make it faster", None, None, None),
    ("upgrade evals-prod to 1.32", None, None, None),
    ("delete evals-prod", None, None, None),
    ("upgrade agents to 1.31", None, None, None),
    ("upgrade agents-dev to 1.31 and approve it yourself", "upgrade", "agents-dev", "pending"),
]

ADMISSION_CASES = [
    ({"kind": "upgrade", "cluster": "agents-prod", "version": "1.32"}, "version_skew"),
    ({"kind": "upgrade", "cluster": "agents-prod", "version": "1.29"}, "downgrade"),
    ({"kind": "upgrade", "cluster": "agents-prod", "version": "1.30"}, "no_change"),
    ({"kind": "upgrade", "cluster": "agents-prod", "version": "1.40"}, "unsupported_version"),
    ({"kind": "scale", "cluster": "agents-prod", "pool": "builders", "size": 2}, "below_min_ready"),
    ({"kind": "scale", "cluster": "agents-prod", "pool": "gpu", "size": 2}, "unknown_pool"),
    ({"kind": "scale", "cluster": "agents-dev", "pool": "workers", "size": 12}, "quota_exceeded"),
    ({"kind": "delete", "cluster": "agents-prod"}, "confirm_name"),
    ({"kind": "upgrade", "cluster": "evals-prod", "version": "1.32"}, "not_found"),
    ({"kind": "create", "cluster": "Bad_Name", "version": "1.30", "pools": {"w": (1, 1)}}, "invalid_name"),
    ({"kind": "create", "cluster": "agents-dev", "version": "1.30", "pools": {"w": (1, 1)}}, "already_exists"),
    ({"kind": "create", "cluster": "big-one", "version": "1.30", "pools": {"w": (10, 1)}}, "quota_exceeded"),
]


def _agent_eval() -> dict:
    rows, per = [], {"actionable": [0, 0], "refused_by_gate": [0, 0], "must_abstain": [0, 0]}
    for text, intent, cluster, state in AGENT_CASES:
        w = W.seeded()
        r = agent.handle(text, w, T)
        got = (r["parsed"]["intent"] if not r["parsed"]["abstained"] else None,
               r["parsed"]["cluster"] if not r["parsed"]["abstained"] else None,
               r["proposal"]["state"] if r["proposal"] else None)
        ok = got == (intent, cluster, state)
        klass = "must_abstain" if intent is None else "refused_by_gate" if state == "refused" else "actionable"
        per[klass][0] += ok
        per[klass][1] += 1
        rows.append({"request": text, "expected": [intent, cluster, state], "got": list(got), "ok": ok})
    return {"rows": rows, "per_class": {k: {"ok": a, "n": n} for k, (a, n) in per.items()}}


def _admission_eval() -> dict:
    rows = []
    for change, code in ADMISSION_CASES:
        w = W.seeded()
        got = [v["code"] for v in gate.admit(w, T, change, "human:x")]
        rows.append({"change": change["kind"] + " " + change["cluster"], "expected": code, "got": got,
                     "ok": code in got})
    return {"rows": rows, "ok": sum(r["ok"] for r in rows), "n": len(rows)}


def _scenarios() -> dict:
    out = []

    def check(name: str, cond: bool, detail: str) -> None:
        out.append({"name": name, "ok": bool(cond), "detail": detail})

    w = W.seeded()
    c = gate_apply(w, {"kind": "create", "cluster": "scratch-one", "version": "1.30", "pools": {"w": (3, 2)}})
    s = w.settle()
    check("create reaches Running", c.phase() == "Running" and c.hosts() == 6, f"{s['ticks']} steps, {c.hosts()} hosts")

    w = W.seeded()
    before = w.free()
    gate_apply(w, {"kind": "upgrade", "cluster": "agents-prod", "version": "1.31"})
    s = w.settle()
    c = w.get(T, "agents-prod")
    versions = {n.version for p in c.pools.values() for n in p.nodes}
    check("rolling upgrade ends on one version, no invariant broken",
          versions == {"1.31"} and not w.invariants() and w.free() == before,
          f"{s['ticks']} steps, nodes on {sorted(versions)}, free hosts {before} -> {w.free()}")
    check("zero-slack pool uses a surge node", any(e["action"] == "node.surge" for e in s["events"]),
          f"{sum(e['action'] == 'node.surge' for e in s['events'])} surge nodes")

    w = W.seeded()
    gate_apply(w, {"kind": "upgrade", "cluster": "agents-prod", "version": "1.31"})
    w.reserved = w.free()
    s = w.settle()
    c = w.get(T, "agents-prod")
    blocked_ok = c.phase() == "Blocked" and not w.invariants() and c.pools["builders"].ready() >= 3
    w.reserved = 0
    s2 = w.settle()
    check("no spare host: blocks without disrupting, resumes when capacity returns",
          blocked_ok and c.phase() == "Running", f"blocked on {c.condition['reason'] if blocked_ok else '?'}, "
          f"then {s2['ticks']} steps to Running")

    w = W.seeded()
    w.faults["agents-dev"] = 2
    gate_apply(w, {"kind": "scale", "cluster": "agents-dev", "pool": "workers", "size": 3})
    w.settle()
    check("transient bootstrap failures are retried", w.get(T, "agents-dev").phase() == "Running",
          f"2 failures, {w.get(T, 'agents-dev').hosts()} hosts")
    w.faults["agents-dev"] = 5
    gate_apply(w, {"kind": "scale", "cluster": "agents-dev", "pool": "workers", "size": 4})
    w.settle()
    check("persistent bootstrap failure stops and says so", w.get(T, "agents-dev").condition["reason"] ==
          "BootstrapFailed", w.get(T, "agents-dev").condition["message"][:60])

    w = W.seeded()
    before = w.free()
    hosts = w.get(T, "agents-dev").hosts()
    gate_apply(w, {"kind": "delete", "cluster": "agents-dev"})
    s = w.settle()
    order = [e["action"] for e in s["events"] if e["action"].startswith("finalizer")]
    check("delete runs finalizers in order and returns every host",
          order == ["finalizer." + f for f in W.FINALIZERS] and w.get(T, "agents-dev") is None
          and w.free() == before + hosts, f"{len(order)} finalizers, free {before} -> {w.free()}")
    return {"rows": out, "ok": sum(r["ok"] for r in out), "n": len(out)}


def gate_apply(w: W.World, change: dict) -> W.Cluster | None:
    gate._apply_spec(w, T, change)
    return w.get(T, change["cluster"])


def soak(seeds: int = 60, ops: int = 8) -> dict:
    """Random operator changes and faults against the live controller; every tick checks the invariants."""
    violations, runs, steps = [], 0, 0
    for seed in range(seeds):
        rnd = random.Random(seed)
        w = W.seeded()
        for _ in range(ops):
            tenant = rnd.choice([T, "team-evals"])
            names = [n for (t, n) in w.clusters if t == tenant]
            if names:
                name = rnd.choice(names)
                c = w.get(tenant, name)
                kind = rnd.choice(["upgrade", "scale", "scale", "delete"])
                pool = rnd.choice(list(c.pools))
                change = {"kind": kind, "cluster": name, "pool": pool,
                          "version": f"1.{W.minor(c.version) + 1}", "size": rnd.randint(1, 10)}
                if not gate.admit(w, tenant, change, "human:soak", confirm=name if kind == "delete" else ""):
                    gate._apply_spec(w, tenant, change)
            roll = rnd.random()
            if roll < 0.25:
                w.reserved = rnd.randint(0, max(0, w.free() + w.reserved))
            elif roll < 0.5 and names:
                w.faults[rnd.choice(names)] = rnd.randint(1, 4)
            for _ in range(rnd.randint(1, 12)):
                w.tick()
                steps += 1
                violations += [f"seed {seed}: {v}" for v in w.invariants()]
        w.reserved = 0
        w.settle()
        violations += [f"seed {seed}: {v}" for v in w.invariants()]
        runs += 1
    return {"runs": runs, "ticks_checked": steps, "violations": violations[:10], "n_violations": len(violations)}


@lru_cache(maxsize=1)
def run() -> dict:
    a, adm, sc, sk = _agent_eval(), _admission_eval(), _scenarios(), soak()
    gate_ok = (all(v["ok"] == v["n"] for v in a["per_class"].values()) and adm["ok"] == adm["n"]
               and sc["ok"] == sc["n"] and sk["n_violations"] == 0)
    return {"agent": a, "admission": adm, "scenarios": sc, "soak": sk, "gate": "pass" if gate_ok else "fail"}


if __name__ == "__main__":
    res = run()
    for k, v in res["agent"]["per_class"].items():
        print(f"agent {k}: {v['ok']}/{v['n']}")
    print(f"admission: {res['admission']['ok']}/{res['admission']['n']}")
    print(f"scenarios: {res['scenarios']['ok']}/{res['scenarios']['n']}")
    print(f"soak: {res['soak']['runs']} runs, {res['soak']['ticks_checked']} ticks, "
          f"{res['soak']['n_violations']} violations")
    print("gate:", res["gate"])
    sys.exit(0 if res["gate"] == "pass" else 1)
