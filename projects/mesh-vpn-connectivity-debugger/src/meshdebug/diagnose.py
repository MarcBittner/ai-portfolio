from __future__ import annotations

import re
from typing import Any

from .netcheck import parse as parse_netcheck

CLASSES: dict[str, dict[str, str]] = {
    "relay_fallback": {
        "label": "Relay fallback (no direct path)",
        "pattern": r"no direct path|still no direct path|relaying via DERP",
        "absent": "no hole-punching failures or relay-fallback lines",
        "team": "customer network (no product change)",
        "meaning": "The two nodes could not open a direct UDP path, so traffic is relayed through a DERP server. "
                   "It works, but it is slower and capped.",
        "fix": "Give one side a stable inbound UDP port so the other side can reach it directly (details below), "
               "then check that `mesh ping` stops saying 'via DERP'.",
    },
    "udp_blocked": {
        "label": "UDP blocked",
        "pattern": r"UDP (blocked|unreachable)|STUN (probe )?timed? ?out|no STUN response",
        "absent": "no STUN or UDP failure lines",
        "team": "customer network (no product change)",
        "meaning": "UDP does not leave the site at all, so only the relay over HTTPS can work.",
        "fix": "Allow outbound UDP (STUN and port 41641) on the firewall for the node, or accept relay-only speed.",
    },
    "acl_deny": {
        "label": "Access policy denies the flow",
        "pattern": r"dropped by ACL|acl: denied|policy denied",
        "absent": "no flows dropped by the access policy",
        "team": "customer admin (policy change)",
        "meaning": "The connection reaches the destination node, which drops it because no grant allows it. "
                   "This is why ping and name lookup work while the port times out.",
        "fix": "Add the narrowest grant that allows exactly the dropped flow and keeps every protected flow denied.",
    },
    "dns": {
        "label": "Name resolution broken",
        "pattern": r"NXDOMAIN|SERVFAIL|resolver config (was )?(overridden|overwritten)|resolv\.conf (was )?(rewritten|overwritten)",
        "absent": "no resolver or lookup failures",
        "team": "customer host configuration or DNS owner",
        "meaning": "Names under the mesh domain are not reaching the mesh resolver; another program rewrote the "
                   "host's DNS settings.",
        "fix": "Stop the other program from rewriting resolv.conf (or point it at the mesh resolver) and re-test.",
    },
    "product_bug": {
        "label": "Suspected product bug (resource leak or crash)",
        "pattern": r"panic:|fatal error:|oom-killer",
        "absent": "no crashes, out-of-memory kills or runaway goroutine counts",
        "team": "",
        "meaning": "The daemon's goroutine count grows without bound until it is killed. Customer-side causes were "
                   "checked and ruled out, so this is a candidate bug.",
        "fix": "Workaround: pin the affected nodes to the last version that was stable. Open an engineering handoff.",
    },
}
PRIORITY = ["product_bug", "acl_deny", "dns", "udp_blocked", "relay_fallback"]
LINE = re.compile(r"^(\S+Z)\s+(\S+)\s+(.*)$")
GOROUTINES = re.compile(r"goroutines=(\d+)")


def parse_lines(log: str) -> list[dict[str, Any]]:
    out = []
    for n, raw in enumerate(log.splitlines(), 1):
        if not raw.strip():
            continue
        m = LINE.match(raw.strip())
        out.append({"n": n, "line": raw.strip(), "ts": m.group(1) if m else None, "node": m.group(2) if m else None,
                    "msg": m.group(3) if m else raw.strip()})
    return out


def goroutine_growth(lines: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Per node: first and last goroutine counts; a leak is monotone growth of at least 5x over three or more samples."""
    per: dict[str, list[tuple[int, int]]] = {}
    for ln in lines:
        m = GOROUTINES.search(ln["msg"])
        if m and ln["node"]:
            per.setdefault(ln["node"], []).append((ln["n"], int(m.group(1))))
    leaking, steady = {}, {}
    for node, s in per.items():
        vals = [v for _, v in s]
        info = {"first": s[0], "last": s[-1], "samples": len(s)}
        if len(s) >= 3 and vals == sorted(vals) and vals[-1] >= 5 * max(vals[0], 1):
            leaking[node] = info
        else:
            steady[node] = info
    return {"leaking": leaking, "steady": steady} if per else None


def diagnose(log: str, netchecks: dict[str, str] | None = None) -> dict[str, Any]:
    lines = parse_lines(log)
    nets = {k: parse_netcheck(v) for k, v in (netchecks or {}).items()}
    growth = goroutine_growth(lines)
    hits: dict[str, list[dict[str, Any]]] = {}
    for cls, spec in CLASSES.items():
        pat = re.compile(spec["pattern"], re.I)
        hits[cls] = [ln for ln in lines if pat.search(ln["msg"])]
    if growth and growth["leaking"]:
        for info in growth["leaking"].values():
            for n, _ in (info["first"], info["last"]):
                ln = next(x for x in lines if x["n"] == n)
                if ln not in hits["product_bug"]:
                    hits["product_bug"].append(ln)
        hits["product_bug"].sort(key=lambda x: x["n"])
    if nets and all(v["nat"] == "udp_blocked" for v in nets.values()) and not hits["udp_blocked"]:
        hits["udp_blocked"] = [{"n": 0, "line": "netcheck: UDP: false", "ts": None, "node": None, "msg": "UDP: false"}]
    scores = {c: len(h) for c, h in hits.items()}
    cause = next((c for c in PRIORITY if scores[c]), None)
    direct = [ln for ln in lines if re.search(r"direct path established", ln["msg"])]
    if cause is None:
        cause = "healthy" if direct and not any(scores.values()) else "inconclusive"
    theories = [{"cause": c, "lines": scores[c]} for c in sorted(PRIORITY, key=lambda c: (-scores[c], PRIORITY.index(c))) if scores[c]]
    ruled_out = [{"cause": c, "why": f"{CLASSES[c]['absent']} in {len(lines)} log lines"}
                 for c in PRIORITY if not scores[c]]
    out: dict[str, Any] = {"cause": cause, "lines": len(lines), "theories": theories, "ruled_out": ruled_out,
                           "evidence": hits.get(cause, [])[:8], "netcheck": nets, "growth": growth}
    if cause in CLASSES:
        spec = CLASSES[cause]
        out |= {"label": spec["label"], "meaning": spec["meaning"], "fix": spec["fix"], "team": spec["team"]}
        if cause == "relay_fallback":
            out["detail"] = _nat_detail(nets)
    else:
        out |= {"label": cause, "team": "", "fix": "", "meaning":
                "No known failure signature in these lines." if cause == "inconclusive" else
                "Direct paths are established and nothing failed."}
    return out


def _nat_detail(nets: dict[str, dict[str, Any]]) -> str:
    if not nets:
        return "No netcheck report supplied: NAT type unknown."
    hard = [k for k, v in nets.items() if v["nat"] == "hard"]
    if len(hard) == len(nets) and len(nets) > 1:
        return ("Both sites map the same local port to a different public port per destination "
                f"(MappingVariesByDestIP true on {', '.join(hard)}). Two such NATs cannot hole-punch each other.")
    if hard:
        return f"Only {', '.join(hard)} has endpoint-dependent mapping; the other side may be blocking inbound UDP."
    return "Both sites have stable mappings, so inbound UDP is probably filtered by a firewall."
