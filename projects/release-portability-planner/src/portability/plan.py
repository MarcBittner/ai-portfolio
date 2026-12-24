"""Which portability work to do first: a site opens only when every one of its blockers is gone."""
from collections import Counter

from .checks import check
from .fixes import confirm, recipe, repair, routine
from .guard import judge
from .load import Site

WORK = {
    "image": "Pull images from the site's own registry",
    "storage": "Choose the storage class per site",
    "shared": "Run exports without a shared disk",
    "ingress": "Choose the ingress class per site",
    "lb": "Publish the API through the ingress",
    "crd": "Make the monitoring rule optional",
    "security": "Meet the restricted pod standard",
    "egress": "Give every outside call a local answer",
    "region": "Keep backups in the site's region",
    "api": "Match API versions to the cluster",
    "sidecar": "Run sidecars on older clusters",
    "node": "Drop the cloud's machine type",
    "identity": "Use each cloud's own workload identity",
}
DAYS = {"image": 2, "storage": 1, "shared": 3, "ingress": 0.5, "lb": 2, "crd": 0.5, "security": 2, "egress": 2,
        "region": 1, "api": 1, "sidecar": 2, "node": 0.5, "identity": 2}


def with_approved(docs, site: Site, approvals: list[dict], dropped: list[str]) -> tuple[list[dict], list[dict]]:
    """Judge each approval again, on top of the ones before it. The browser's word is not enough."""
    out = []
    for a in approvals:
        if a["site"] != site.name:
            continue
        f = next((f for f in check(docs, site) if f.key == a["finding"]), None)
        got = judge(docs, site, f, a["patches"]) if f else None
        if not got or not got["ok"]:
            why = next(c["says"] for c in got["checks"] if not c["ok"]) if got else "The problem is not there any more."
            dropped.append(f"{site.name}: an approved patch no longer counts. {why}")
            continue
        out.append(a)
        docs = repair(docs, site, set(), [a["patches"]])[0]
    return docs, out


def _site(docs, site: Site, approvals, dropped) -> dict:
    found = check(docs, site)
    now, approved = with_approved(docs, site, approvals, dropped)
    kinds = {f.kind for f in found}
    _, patches, left = repair(now, site, kinds | set(WORK))
    left_keys = {f.key for f in left}
    rows = []
    for f in found:
        open_question = f.key in left_keys
        way = "routine" if not open_question else (
            "decision" if recipe(docs, site, f) or f.kind in ("shared", "egress") else "none")
        if not open_question and routine(docs, site, f) is None:
            way = "approved"
        rows.append({"key": f.key, "kind": f.kind, "resource": f.resource, "subject": f.subject, "path": f.path,
                     "says": f.says, "way": way, "confirm": confirm(docs, site, f) if way == "routine" else ""})
    if not found:
        state = "today"
    elif not left:
        state = "ready"
    else:
        state = "none" if any(r["way"] == "none" for r in rows) or not left_keys <= {r["key"] for r in rows} else "decision"
    return {"name": site.name, "platform": site.platform, "kubernetes": site.kubernetes, "value": site.value,
            "state": state, "kinds": sorted(kinds, key=list(WORK).index), "findings": rows,
            "_patches": [p for a in approved for p in a["patches"]] + patches, "_approved": approved, "left_after": len(left)}


def _total(sites, done: set[str]) -> tuple[float, list[str]]:
    opened = [s for s in sites if s["state"] == "today" or (s["state"] == "ready" and set(s["kinds"]) <= done)]
    return sum(s["value"] for s in opened), [s["name"] for s in opened]


def _choices(sites, costs):
    """Every combination of the work that a reachable site needs. There are 13 kinds, so at most 8,192."""
    ready = [s for s in sites if s["state"] == "ready"]
    kinds = sorted({k for s in ready for k in s["kinds"]}, key=list(WORK).index)
    bit = {k: 1 << i for i, k in enumerate(kinds)}
    # Only a union of whole sites can open anything, so other combinations are waste.
    unions = {0}
    for m in {sum(bit[k] for k in s["kinds"]) for s in ready}:
        unions |= {u | m for u in unions}
    for u in unions:
        done = {k for k in kinds if u & bit[k]}
        value, opened = _total(sites, done)
        yield done, sum(costs[k] for k in done), value, opened


def plan(docs: list[dict], sites: list[Site], days: float, costs: dict[str, float], approvals: list[dict]) -> dict:
    dropped: list[str] = []
    rows = [_site(docs, s, approvals, dropped) for s in sites]
    choices = list(_choices(rows, costs))
    chosen, used, value, opened = max((c for c in choices if c[1] <= days), key=lambda c: (c[2], len(c[3]), -c[1]))
    # The next step keeps what is open. A bigger budget may still find a better mix.
    more = min((c for c in choices if c[2] > value and set(opened) <= set(c[3])), key=lambda c: (c[1], -c[2]), default=None)

    counts = Counter(k for s in rows for k in s["kinds"])
    left, common = days, set()
    for k in sorted(counts, key=lambda k: (-counts[k], costs[k], list(WORK).index(k))):
        if costs[k] <= left:
            common.add(k)
            left -= costs[k]
    common_value, common_open = _total(rows, common)

    for s in rows:
        if s["state"] == "ready":
            s["state"] = "opens" if s["name"] in opened else "later"
        s["missing"] = [k for k in s["kinds"] if k not in chosen]
        s["patches"] = len(s["_patches"])
    order = list(WORK).index
    return {
        "sites": rows, "dropped": dropped, "days": days, "days_used": used, "value": value, "opened": opened,
        "chosen": sorted(chosen, key=order),
        "all_value": sum(s["value"] for s in rows),
        "work": [{"kind": k, "title": WORK[k], "days": costs[k], "blocks": counts[k], "chosen": k in chosen,
                  "serves": [s["name"] for s in rows if s["state"] == "opens" and k in s["kinds"]]}
                 for k in sorted(counts, key=lambda k: (k not in chosen, -counts[k], order(k)))],
        "common_first": {"kinds": sorted(common, key=order), "value": common_value, "opened": common_open,
                         "days": days - left},
        "next": None if more is None else {"days": more[1], "value": more[2], "kinds": sorted(more[0], key=order),
                                           "opens": [n for n in more[3] if n not in opened]},
    }
