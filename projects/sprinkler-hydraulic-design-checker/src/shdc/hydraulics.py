"""Tree-network hydraulic calculation: Hazen-Williams friction, K-factor heads, remote-area selection."""

import math

from .model import C_FACTOR, ELBOW_FT, HAZARDS, ID_IN, PSI_PER_FT, TEE_FT, Design, Network

DEFAULT_K = 5.6
MAX_VELOCITY = 20.0
MIN_HEAD_PSI = 7.0
MAX_PSI = 175.0
THIN_MARGIN = 5.0


class NetworkError(ValueError):
    pass


def friction_per_ft(q: float, size: str) -> float:
    return 4.52 * q**1.85 / (C_FACTOR**1.85 * ID_IN[size] ** 4.87)


def velocity(q: float, size: str) -> float:
    return 0.4085 * q / ID_IN[size] ** 2


def available(design: Design, q: float) -> float:
    return design.static - (design.static - design.residual) * (q / design.test_flow) ** 1.85


def tree(net: Network):
    ids = {n.id: n for n in net.nodes}
    if len(ids) != len(net.nodes):
        raise NetworkError("duplicate node ids")
    if net.source not in ids:
        raise NetworkError("source node missing")
    adj: dict[str, list] = {i: [] for i in ids}
    for p in net.pipes:
        if p.a not in ids or p.b not in ids:
            raise NetworkError(f"pipe {p.id} joins an unknown node")
        if p.size not in ID_IN:
            raise NetworkError(f"pipe {p.id} has unknown size {p.size}")
        adj[p.a].append((p.b, p))
        adj[p.b].append((p.a, p))
    parent: dict[str, tuple[str, object]] = {}
    order = [net.source]
    seen = {net.source}
    for cur in order:
        for nxt, p in adj[cur]:
            if nxt in seen:
                if parent.get(cur, (None,))[0] != nxt:
                    raise NetworkError("the piping contains a loop; this calculator solves tree networks only")
                continue
            seen.add(nxt)
            parent[nxt] = (cur, p)
            order.append(nxt)
    if len(seen) != len(ids):
        raise NetworkError("some nodes are not connected to the source: " + ", ".join(sorted(set(ids) - seen)))
    return ids, parent, order


def pipe_length(p, ids) -> tuple[float, float]:
    a, b = ids[p.a], ids[p.b]
    geo = math.dist((a.x, a.y, a.z), (b.x, b.y, b.z))
    eq = sum({"elbow": ELBOW_FT, "tee": TEE_FT}.get(f, {}).get(p.size, 0) for f in p.fit)
    return geo, float(eq)


def _head_k(n) -> float:
    return n.k if n.k else DEFAULT_K


def remote_area(net: Network, design: Design, ids, parent, order) -> list[str]:
    haz = HAZARDS[design.hazard]
    dist = {net.source: 0.0}
    for n in order[1:]:
        par, p = parent[n]
        dist[n] = dist[par] + sum(pipe_length(p, ids))
    heads = sorted((n for n in order if ids[n].k is not None), key=lambda n: -dist[n])
    if not heads:
        raise NetworkError("no sprinklers in the drawing")
    need = math.ceil(haz["area"] / design.coverage)
    return heads[:need]


def _flow_at(net, ids, parent, order, active, ps):
    """Pressure/flow state at riser pressure ps. Picard iteration on node pressures; the relaxation shrinks whenever the step stops contracting."""
    p_node = dict.fromkeys(order, ps)
    q_head = dict.fromkeys(active, 0.0)
    q_pipe: dict[str, float] = {}
    w, prev = 0.5, float("inf")
    for _ in range(600):
        for n in active:
            q_head[n] = _head_k(ids[n]) * math.sqrt(max(p_node[n], 0.0))
        q_pipe = {n: q_head.get(n, 0.0) for n in order}
        for n in reversed(order[1:]):
            q_pipe[parent[n][0]] += q_pipe[n]
        new = {net.source: ps}
        for n in order[1:]:
            par, p = parent[n]
            geo, eq = pipe_length(p, ids)
            new[n] = new[par] - friction_per_ft(q_pipe[n], p.size) * (geo + eq) - PSI_PER_FT * (ids[n].z - ids[par].z)
        delta = max(abs(new[n] - p_node[n]) for n in order)
        if delta < 1e-6:
            return new, q_head, q_pipe
        if delta > 0.9 * prev:
            w = max(w * 0.6, 0.02)
        prev = delta
        p_node = {n: (1 - w) * p_node[n] + w * new[n] for n in order}
    raise NetworkError("the piping is far too small for this flow: no stable solution")


def solve(net: Network, design: Design) -> dict:
    if design.hazard not in HAZARDS:
        raise NetworkError("unknown hazard class")
    haz = HAZARDS[design.hazard]
    ids, parent, order = tree(net)
    active = remote_area(net, design, ids, parent, order)
    q_min = haz["density"] * design.coverage
    def enough(ps_: float) -> bool:
        _, qh, _ = _flow_at(net, ids, parent, order, active, ps_)
        return all(qh[n] >= max(q_min, _head_k(ids[n]) * math.sqrt(MIN_HEAD_PSI)) for n in active)

    lo, hi = 0.0, 10.0
    while not enough(hi):
        lo, hi = hi, hi * 2
        if hi > 800:
            raise NetworkError("the minimum head flow cannot be reached below 800 psi at the source")
    for _ in range(50):
        mid = (lo + hi) / 2
        if enough(mid):
            hi = mid
        else:
            lo = mid
    ps = hi
    p_node, q_head, q_pipe = _flow_at(net, ids, parent, order, active, ps)
    sprinkler_q = q_pipe[net.source]
    demand = sprinkler_q + haz["hose"]
    pipes = []
    for n in order[1:]:
        par, p = parent[n]
        geo, eq = pipe_length(p, ids)
        q = q_pipe[n]
        pipes.append(
            {"id": p.id, "from": par, "to": n, "size": p.size, "length": round(geo, 2), "eq": eq, "flow": round(q, 2),
             "velocity": round(velocity(q, p.size), 2), "friction": round(friction_per_ft(q, p.size) * (geo + eq), 3),
             "p_in": round(p_node[par], 2), "p_out": round(p_node[n], 2)}
        )
    heads = [{"id": n, "flow": round(q_head[n], 2), "pressure": round(p_node[n], 2)} for n in active]
    avail = available(design, demand)
    result = {
        "required_psi": round(ps, 2), "sprinkler_gpm": round(sprinkler_q, 2), "hose_gpm": haz["hose"], "demand_gpm": round(demand, 2),
        "available_psi": round(avail, 2), "margin_psi": round(avail - ps, 2), "min_head_flow": round(max(q_min, DEFAULT_K * math.sqrt(MIN_HEAD_PSI)), 2),
        "density": haz["density"], "remote_heads": heads, "pipes": pipes, "pressures": {n: round(v, 2) for n, v in p_node.items()},
        "active": active, "n_heads": sum(1 for n in net.nodes if n.k is not None),
    }
    result["checks"] = checks(result, design, haz)
    result["ok"] = all(c["status"] != "fail" for c in result["checks"])
    return result


def checks(r: dict, design: Design, haz: dict) -> list[dict]:
    out = []

    def add(cid, label, status, detail):
        out.append({"id": cid, "label": label, "status": status, "detail": detail})

    m = r["margin_psi"]
    add("supply", "Water supply covers the demand", "fail" if m < 0 else "warn" if m < THIN_MARGIN else "pass",
        f"demand {r['demand_gpm']} gpm needs {r['required_psi']} psi at the riser; the supply gives {r['available_psi']} psi (margin {m} psi)")
    fast = sorted((p for p in r["pipes"] if p["velocity"] > MAX_VELOCITY), key=lambda p: -p["velocity"])
    add("velocity", f"Pipe velocity at most {MAX_VELOCITY:g} ft/s", "fail" if fast else "pass",
        ("; ".join(f"{p['id']} ({p['size']} in) {p['velocity']} ft/s" for p in fast[:4])) if fast else "no pipe above the limit")
    hi = max(r["pressures"].values())
    add("max_psi", f"No node above {MAX_PSI:g} psi", "fail" if hi > MAX_PSI else "pass", f"highest {hi} psi")
    cov_ok = design.coverage <= haz["max_cover"]
    add("coverage", f"Coverage per head at most {haz['max_cover']} ft2", "pass" if cov_ok else "fail",
        f"each head covers {design.coverage:g} ft2" + ("" if cov_ok else "; fix by moving heads, not by pipe size"))
    return out
