"""A read-only openCypher subset: MATCH one path pattern of 1-3 hops anchored on one named node,
RETURN one variable's name. Everything else is refused with a reason a person can act on."""

import re

from . import graph

WRITE = re.compile(r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|CALL|LOAD|DROP|FOREACH)\b", re.I)
NODE = re.compile(r"\(\s*(\w*)\s*(?::\s*(\w+))?\s*(?:\{\s*name\s*:\s*(['\"])(.*?)\3\s*\})?\s*\)")
REL = re.compile(r"(<)?-\[\s*\w*\s*:\s*(\w+)\s*\]-(>)?")
QUERY = re.compile(r"^\s*MATCH\s+(.+?)\s+RETURN\s+(DISTINCT\s+)?(\w+)\.name(?:\s+AS\s+\w+)?\s*;?\s*$", re.I | re.S)


class Refused(ValueError):
    pass


def parse(text: str) -> dict:
    text = (text or "").strip().strip("`").strip()
    if text.lower().startswith("cypher"):
        text = text[6:]
    if WRITE.search(text):
        raise Refused("write or procedure clause refused: this endpoint is read-only")
    m = QUERY.match(text)
    if not m:
        raise Refused("expected: MATCH <path pattern> RETURN <var>.name")
    pattern, ret = m.group(1), m.group(3)
    nodes, rels, pos = [], [], 0
    nm = NODE.match(pattern, pos)
    if not nm:
        raise Refused("pattern must start with a node like (s:Supplier {name:'...'})")
    nodes.append(nm)
    pos = nm.end()
    while pos < len(pattern):
        rm = REL.match(pattern, pos)
        if not rm:
            raise Refused(f"could not read the pattern near: {pattern[pos:pos + 30]!r}")
        nm = NODE.match(pattern, rm.end())
        if not nm:
            raise Refused("every relationship must end in a node")
        rels.append(rm)
        nodes.append(nm)
        pos = nm.end()
    if not 1 <= len(rels) <= 3:
        raise Refused("pattern must have 1 to 3 relationships")
    out_nodes = [{"var": n.group(1), "label": n.group(2), "name": n.group(4)} for n in nodes]
    out_rels = []
    for r in rels:
        left, right = bool(r.group(1)), bool(r.group(3))
        if left == right:
            raise Refused("each relationship needs exactly one direction arrow")
        out_rels.append({"type": r.group(2).upper(), "forward": right})
    return {"nodes": out_nodes, "rels": out_rels, "return": ret}


def validate(q: dict) -> list[dict]:
    checks = []

    def add(rule, ok, detail):
        checks.append({"rule": rule, "ok": bool(ok), "detail": detail})

    bad_labels = [n["label"] for n in q["nodes"] if n["label"] and n["label"] not in graph.LABELS]
    add("labels exist in the schema", not bad_labels, f"unknown label {bad_labels[0]}" if bad_labels else "all labels known")
    for i, r in enumerate(q["rels"]):
        if r["type"] not in graph.SCHEMA:
            add(f"relationship {i + 1} type", False, f"unknown relationship type {r['type']}")
            continue
        src, dst = graph.SCHEMA[r["type"]]
        a, b = q["nodes"][i]["label"], q["nodes"][i + 1]["label"]
        if not r["forward"]:
            a, b = b, a
        ok = (a in (None, src)) and (b in (None, dst))
        add(f"relationship {i + 1} direction", ok, f"{r['type']} runs {src} -> {dst}" + ("" if ok else f", query has {a} -> {b}"))
    anchors = [n for n in q["nodes"] if n["name"]]
    add("exactly one named anchor", len(anchors) == 1, f"{len(anchors)} named node(s)")
    if len(anchors) == 1:
        a = anchors[0]
        real = graph.find(a["name"])
        ok = real is not None and (a["label"] in (None, graph.LABEL_OF.get(real)))
        add("anchor exists in the graph", ok, f"{a['name']!r} " + (f"is a {graph.LABEL_OF[real]}" if real else "is not in the graph"))
    vars_ = [n["var"] for n in q["nodes"] if n["var"]]
    add("returned variable is bound", q["return"] in vars_, f"RETURN {q['return']}.name")
    return checks


def execute(q: dict) -> dict:
    nodes, rels = q["nodes"], q["rels"]
    anchor_i = next(i for i, n in enumerate(nodes) if n["name"])
    anchor = graph.find(nodes[anchor_i]["name"])
    paths = [[anchor]]
    for i in range(anchor_i, len(rels)):
        paths = [p + [nxt] for p in paths for nxt in graph.neighbours(p[-1], rels[i]["type"], rels[i]["forward"])
                 if nodes[i + 1]["label"] in (None, graph.LABEL_OF[nxt])]
    for i in range(anchor_i - 1, -1, -1):
        paths = [[prv] + p for p in paths for prv in graph.neighbours(p[0], rels[i]["type"], not rels[i]["forward"])
                 if nodes[i]["label"] in (None, graph.LABEL_OF[prv])]
    ret_i = next(i for i, n in enumerate(nodes) if n["var"] == q["return"])
    values = sorted({p[ret_i] for p in paths})
    hops = [{"type": r["type"], "forward": r["forward"]} for r in rels]
    return {"values": values, "paths": [{"nodes": p, "hops": hops} for p in paths]}


def run(text: str) -> dict:
    try:
        q = parse(text)
    except Refused as exc:
        return {"ok": False, "checks": [{"rule": "query shape", "ok": False, "detail": str(exc)}], "values": [], "paths": []}
    checks = [{"rule": "query shape", "ok": True, "detail": f"{len(q['rels'])}-hop read-only MATCH"}] + validate(q)
    if not all(c["ok"] for c in checks):
        return {"ok": False, "checks": checks, "values": [], "paths": []}
    return {"ok": True, "checks": checks, **execute(q)}
