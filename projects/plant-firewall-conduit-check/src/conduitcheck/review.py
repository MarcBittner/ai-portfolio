"""One verdict for one change: does it open a path, does it meet the ticket, does it break production."""

from itertools import permutations

from .analyze import decided, lookup, never_matching, unplaced, violations
from .fortios import Config, apply_change, diff_script
from .sample import REQUIRED_FLOWS, TICKET, ZONES


def accepted(config, hop):
    return lookup(config, *hop)["action"] == "accept"


def matrix(config: Config, bad):
    broken = {tuple(v["pair"]) for v in bad}
    cells = {}
    for source, target in permutations(ZONES, 2):
        if (source, target) in broken:
            state = "violation"
        elif any(own and policy.action == "accept" for policy, own, _ in decided(config, source, target)):
            state = "conduit"
        else:
            state = "closed"
        cells[f"{source}>{target}"] = state
    return cells


def review(base: Config, change: str):
    after = apply_change(base, change)
    bad = violations(after)
    flows = [
        {"name": name, "src": src, "dst": dst, "service": f"{proto}/{port}",
         "ok": accepted(after, (src, dst, proto, port))}
        for name, src, dst, proto, port in REQUIRED_FLOWS
    ]
    via = next((name for name, hops in TICKET["paths"] if all(accepted(after, h) for h in hops)), None)
    old = {p.id: p for p in base.policies}
    idle = never_matching(after, [p.id for p in after.policies if old.get(p.id) != p])
    outside = unplaced(after)
    if after == base:
        verdict = "NO CHANGE"
    elif bad:
        verdict = "BLOCKED"
    elif via is None or idle or outside or not all(f["ok"] for f in flows):
        verdict = "NOT READY"
    else:
        verdict = "PASS"
    return {
        "verdict": verdict,
        "violations": [{k: v for k, v in found.items() if k != "boxes"} for found in bad],
        "need": {"met": via is not None, "via": via},
        "flows": flows,
        "never_matches": idle,
        "unplaced": outside,
        "matrix": matrix(after, bad),
        "order": [{"id": p.id, "name": p.name, "action": p.action, "changed": old.get(p.id) != p}
                  for p in after.policies],
    }


def rollback(base: Config, after: Config) -> str:
    return diff_script(after, base)
