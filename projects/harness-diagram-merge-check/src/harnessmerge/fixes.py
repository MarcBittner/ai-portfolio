"""Search for wiring changes that clear every finding, lightest first. Loads are never changed."""
import secrets
from itertools import combinations

from .drawing import FUSES, GAUGES, Invalid, apply, describe
from .physics import FUSE_LOADING, depths, solve

SHOWN = 3


def path_to_battery(doc: dict, node: str) -> list[str]:
    depth, path = depths(doc), []
    while depth.get(node):
        for k, w in doc["wires"].items():
            ends = (w["a"], w["b"])
            if node in ends:
                far = ends[1] if ends[0] == node else ends[0]
                if depth.get(far, 99) < depth[node]:
                    path.append(k)
                    node = far
                    break
    return path


def _paths(doc, findings):
    loads = [k for k, n in doc["nodes"].items() if n["kind"] == "load"]
    ends = []
    for f in findings:
        if f["target"] in doc["wires"]:
            w = doc["wires"][f["target"]]
            ends += [w["a"], w["b"]]
        elif f["target"] in loads:
            ends.append(f["target"])
        else:
            ends += loads
    return {end: path_to_battery(doc, end) for end in dict.fromkeys(ends)}


def put(key, field, value):
    return {"kind": "set", "target": "wire", "key": key, "field": field, "value": value}


def _wire_changes(doc, paths, locked):
    singles = []
    for k in dict.fromkeys(k for path in paths.values() for k in path):
        if k in locked:
            continue
        w = doc["wires"][k]
        singles += [[put(k, "awg", g)] for g in GAUGES if g < w["awg"]]
        if w["fuse"]:
            at = FUSES.index(w["fuse"])
            singles += [[put(k, "fuse", f)] for f in FUSES[max(0, at - 2):at + 3] if f != w["fuse"]]
    return singles


def _own_feeds(doc, paths, locked):
    """Take a load off a shared run and feed it straight from the fuse panel."""
    panel = next(k for k, n in doc["nodes"].items() if n["kind"] == "panel")
    for end, path in paths.items():
        touching = [k for k, w in doc["wires"].items() if end in (w["a"], w["b"])]
        if doc["nodes"][end]["kind"] != "load" or len(touching) != 1 or len(path) < 3 or touching[0] in locked:
            continue
        run = [k for k in path if panel not in path_ends_beyond(doc, path, k)]
        old = doc["wires"][touching[0]]
        length = round(sum(doc["wires"][k]["length"] for k in run), 1)
        for gauge in GAUGES:
            for fuse in FUSES:
                if fuse * FUSE_LOADING * 24 < doc["nodes"][end]["power"]:
                    continue
                wire = {"id": f"w-{secrets.token_hex(4)}", "a": panel, "b": end, "awg": gauge, "length": length,
                        "fuse": fuse, "bundle": old["bundle"]}
                yield [{"kind": "remove", "key": old["id"]}, {"kind": "add", "wire": wire}]
                break


def path_ends_beyond(doc, path, key):
    """Nodes on the load's side of `key`; empty for wires between the load and the panel."""
    nodes, before = set(), path[:path.index(key)]
    for k in before:
        nodes |= {doc["wires"][k]["a"], doc["wires"][k]["b"]}
    return nodes


def attempt(doc: dict, ops: list[dict]) -> tuple[dict, dict]:
    for op in ops:
        doc = apply(doc, op)
    return doc, solve(doc)


def option(doc: dict, ops: list[dict], by: str) -> dict:
    before = solve(doc)
    fixed, solved = attempt(doc, ops)
    words, trial = [], doc
    for op in ops:
        after = apply(trial, op)
        words.append(describe(trial if op["kind"] == "remove" else after, op))
        trial = after
    results = []
    for f in before["findings"]:
        node = fixed["nodes"].get(f["target"])
        if node and node["kind"] == "load" and node["id"] in solved["nodes"]:
            results.append(f"{node['label']} gets {solved['nodes'][node['id']]['volts']:.2f} V, needs {node['min_v']:g} V")
    return {"id": secrets.token_hex(4), "by": by, "ops": ops, "title": "; ".join(words),
            "grams": round(solved["grams"] - before["grams"], 1),
            "result": "; ".join(dict.fromkeys(results)) or "Every rule passes"}


def search(doc: dict, locked: set[str]) -> dict:
    findings = solve(doc)["findings"]
    if not findings:
        return {"options": [], "tested": 0}
    paths = _paths(doc, findings)
    singles = _wire_changes(doc, paths, locked)
    pairs = [a + b for a, b in combinations(singles, 2) if (a[0]["key"], a[0]["field"]) != (b[0]["key"], b[0]["field"])]
    passing, tested = {}, 0
    for ops in [*singles, *_own_feeds(doc, paths, locked), *pairs]:
        try:
            _, solved = attempt(doc, ops)
        except Invalid:
            continue
        tested += 1
        if solved["findings"]:
            continue
        # One answer per set of wires, so three offers are three different ideas.
        idea = tuple(sorted({o.get("key", "new") for o in ops}))
        if idea not in passing or solved["grams"] < passing[idea][0]:
            passing[idea] = (solved["grams"], ops)
    single = {i for i in passing if len(i) == 1}
    ideas = [p for i, p in passing.items() if len(i) == 1 or "new" in i or not any(s[0] in i for s in single)]
    ideas.sort(key=lambda p: p[0])
    return {"options": [option(doc, ops, "rules") for _, ops in ideas[:SHOWN]], "tested": tested}
