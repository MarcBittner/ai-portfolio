import math
import random
from itertools import combinations


class InputError(ValueError):
    pass


MAX_NODES = 32
LEAF_SLOW = 0.8
LEAVES = "ABCD"


def sample(repaired=False):
    rng = random.Random(7)
    names = [f"{leaf.lower()}{i}" for leaf in LEAVES for i in range(1, 5)]
    lines = ["# made-up results: 16 rented nodes, 4 leaf switches", "# node NAME leaf=SWITCH read=GB/s"]
    for n in names:
        read = 23 if n == "d2" else rng.randint(43, 48)
        lines.append(f"node {n} leaf={n[0].upper()} read={read}")
    lines.append("# link NODE NODE all-reduce GB/s between the two")
    for a, b in combinations(names, 2):
        bw = rng.randint(362, 378) if a[0] == b[0] else rng.randint(344, 362)
        if "c" in (a[0], b[0]) and a[0] != b[0] and not repaired:
            bw = rng.randint(128, 156)
        if "b3" in (a, b):
            bw = rng.randint(171, 196)
        lines.append(f"link {a} {b} {bw}")
    return "\n".join(lines) + "\n"


SAMPLE_JOBS = """# job  nodes  priority (higher starts first)
pretrain-sweep 12 100
rl-finetune 4 80
eval-agents 3 60
interp-probes 2 40
"""


def _number(text, where):
    try:
        v = float(text)
    except ValueError:
        v = math.nan
    if not math.isfinite(v) or v < 0 or v > 100_000:
        raise InputError(f"{where}: '{text[:20]}' is not a number from 0 to 100000")
    return v


def parse(text):
    nodes, links = {}, {}
    for no, raw in enumerate(text.splitlines(), 1):
        parts = raw.split("#")[0].split()
        if not parts:
            continue
        where = f"line {no}"
        if parts[0] == "node" and len(parts) == 4:
            fields = dict(p.split("=", 1) for p in parts[2:] if "=" in p)
            if set(fields) != {"leaf", "read"} or not fields["leaf"]:
                raise InputError(f"{where}: a node line is 'node NAME leaf=SWITCH read=GB/s'")
            if parts[1] in nodes:
                raise InputError(f"{where}: node {parts[1][:20]} is listed twice")
            nodes[parts[1]] = {"leaf": fields["leaf"][:12], "read": _number(fields["read"], f"{where}: read")}
        elif parts[0] == "link" and len(parts) == 4:
            a, b = parts[1], parts[2]
            for n in (a, b):
                if n not in nodes:
                    raise InputError(f"{where}: node {n[:20]} has no 'node' line above")
            if a == b:
                raise InputError(f"{where}: a link needs two different nodes")
            key = tuple(sorted((a, b)))
            if key in links:
                raise InputError(f"{where}: the link {a} {b} is listed twice")
            links[key] = _number(parts[3], f"{where}: bandwidth")
        else:
            raise InputError(f"{where}: start with 'node NAME leaf=.. read=..' or 'link A B GB/s'")
    if not 2 <= len(nodes) <= MAX_NODES:
        raise InputError(f"give 2 to {MAX_NODES} nodes; found {len(nodes)}")
    return nodes, links


def parse_jobs(text):
    jobs = []
    for no, raw in enumerate(text.splitlines(), 1):
        parts = raw.split("#")[0].split()
        if not parts:
            continue
        if len(parts) != 3 or not (parts[1].isdecimal() and parts[2].isdecimal()) or int(parts[1]) < 1:
            raise InputError(f"jobs line {no}: write 'name nodes priority', for example 'train 4 80'")
        jobs.append((parts[0][:30], int(parts[1]), int(parts[2])))
    if len(jobs) > 50:
        raise InputError("jobs: at most 50")
    return jobs


def diagnose(nodes, links, nccl_floor, read_floor):
    slow = {k for k, v in links.items() if v < nccl_floor}
    held = {}
    bad_nodes = set()
    for n, info in nodes.items():
        mine = [k for k in links if n in k]
        near = [k for k in mine if nodes[k[0]]["leaf"] == nodes[k[1]]["leaf"]]
        judge = near if len(near) >= 2 else mine
        if len(judge) >= 2 and sum(k in slow for k in judge) * 2 > len(judge):
            bad_nodes.add(n)
            held[n] = [f"slow to {sum(k in slow for k in mine)} of {len(mine)} peers, its own switch included: suspect the node (NIC, cable, PCIe)"]
        if info["read"] < read_floor:
            held.setdefault(n, []).append(f"storage read {info['read']:g} GB/s, floor {read_floor:g}")
        if not mine:
            held.setdefault(n, []).append("no link measured")

    leaves = sorted({i["leaf"] for i in nodes.values()})
    cross = {leaf: [] for leaf in leaves}
    for k in links:
        a, b = (nodes[n]["leaf"] for n in k)
        if a != b and not bad_nodes & set(k):
            cross[a].append(k)
            cross[b].append(k)
    suspects = [leaf for leaf, ks in cross.items() if len(ks) >= 2 and sum(k in slow for k in ks) >= LEAF_SLOW * len(ks)]
    either_side = len(suspects) == 2 and len(leaves) == 2

    def explained(k):
        return bool(bad_nodes & set(k)) or (nodes[k[0]]["leaf"] != nodes[k[1]]["leaf"] and any(nodes[n]["leaf"] in suspects for n in k))

    unexplained = sorted(k for k in slow if not explained(k))
    missing = len(nodes) * (len(nodes) - 1) // 2 - len(links)
    return {"slow": slow, "held": held, "bad_leaves": suspects, "either_side": either_side, "unexplained": unexplained, "missing": missing}


def place(nodes, links, d, jobs):
    """All-or-nothing placement, highest priority first. A job spans switches only over measured, full-speed links."""
    free = {n for n in nodes if n not in d["held"]}
    out = []

    def fits(group, n):
        return all(tuple(sorted((n, m))) in links and tuple(sorted((n, m))) not in d["slow"] for m in group)

    for name, need, priority in sorted(jobs, key=lambda j: -j[2]):
        by_leaf = {}
        for n in sorted(free):
            by_leaf.setdefault(nodes[n]["leaf"], []).append(n)
        pick, best = [], 0
        for _, members in sorted(by_leaf.items(), key=lambda x: (len(x[1]) < need, len(x[1]) if len(x[1]) >= need else -len(x[1]), x[0])):
            for n in members:
                if len(pick) < need and fits(pick, n):
                    pick.append(n)
        best = len(pick)
        if best == need:
            free -= set(pick)
            out.append({"job": name, "need": need, "priority": priority, "nodes": pick, "switches": sorted({nodes[n]["leaf"] for n in pick}), "why": ""})
        else:
            out.append({"job": name, "need": need, "priority": priority, "nodes": [], "switches": [],
                        "why": f"waits: needs {need} nodes together, found {best} that are free and full speed to each other"})
    return out, sorted(free)


def message(nodes, links, d, nccl_floor, read_floor, verdict):
    lines = [f"Subject: acceptance test result: {verdict}", "", f"We tested {len(nodes)} nodes. Floors: {nccl_floor:g} GB/s all-reduce between two nodes, {read_floor:g} GB/s storage read per node.", ""]
    for leaf in d["bad_leaves"]:
        ks = [k for k in links if (nodes[k[0]]["leaf"] == leaf) != (nodes[k[1]]["leaf"] == leaf) and k in d["slow"] and not set(k) & set(d["held"])]
        lo, hi = min(links[k] for k in ks), max(links[k] for k in ks)
        lines.append(f"- Switch {leaf}: {len(ks)} paths from its nodes to other switches run at {lo:g} to {hi:g} GB/s. Please check the uplinks of switch {leaf} (link count, speed, error counters, routing).")
    if d["either_side"]:
        lines.append("  With two switches we cannot tell which side is at fault; please check both.")
    for n, why in sorted(d["held"].items()):
        lines.append(f"- Node {n} (switch {nodes[n]['leaf']}): {'; '.join(why)}.")
    for a, b in d["unexplained"][:10]:
        lines.append(f"- Path {a} to {b}: {links[(a, b)]:g} GB/s. One slow path; we will re-run it.")
    if d["missing"]:
        lines.append(f"- {d['missing']} node pairs are not measured yet.")
    if verdict == "ACCEPT":
        lines.append("All measured paths and nodes meet the floors. We accept the delivery.")
    else:
        lines += ["", "We do not accept the items above. Please send a repair time, and we will run the same test again."]
    return "\n".join(lines)


def evaluate(results, jobs_text, nccl_floor, read_floor, rate, days):
    nodes, links = parse(results)
    jobs = parse_jobs(jobs_text)
    d = diagnose(nodes, links, nccl_floor, read_floor)
    clean = not (d["held"] or d["slow"] or d["missing"])
    verdict = "ACCEPT" if clean else ("REJECT" if len(d["held"]) == len(nodes) else "ACCEPT IN PART")
    placed, idle = place(nodes, links, d, jobs)
    order = sorted(nodes, key=lambda n: (nodes[n]["leaf"], n))
    return {
        "verdict": verdict,
        "nodes": [{"name": n, "leaf": nodes[n]["leaf"], "read": nodes[n]["read"], "held": d["held"].get(n, [])} for n in order],
        "usable": len(nodes) - len(d["held"]),
        "bad_leaves": d["bad_leaves"],
        "either_side": d["either_side"],
        "unexplained": [{"a": a, "b": b, "gbs": links[(a, b)]} for a, b in d["unexplained"]],
        "missing": d["missing"],
        "links": [{"a": a, "b": b, "gbs": v, "slow": v < nccl_floor} for (a, b), v in links.items()],
        "jobs": placed,
        "idle": idle,
        "credit": {"nodes": len(d["held"]), "amount": round(len(d["held"]) * rate * 24 * days, 2)},
        "message": message(nodes, links, d, nccl_floor, read_floor, verdict),
    }
