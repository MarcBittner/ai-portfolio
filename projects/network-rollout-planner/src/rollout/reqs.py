"""Requirement lines: `allow|deny <src> -> <dst>:<ports> [note]`, and probe derivation from them."""

from __future__ import annotations

import re

from .netmodel import PORT_RE

LINE = re.compile(r"^(allow|deny)\s+(\S+)\s*->\s*(\S+?):(\d[\d,\-]*)\s*(?:\[(\w+)\])?\s*$")
MAX_LINES = 40


class ReqError(ValueError):
    pass


def parse(text: str) -> list[dict]:
    out = []
    lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if len(lines) > MAX_LINES:
        raise ReqError(f"at most {MAX_LINES} requirement lines")
    for i, ln in enumerate(lines, 1):
        m = LINE.match(ln)
        if not m or not PORT_RE.match(m.group(4)):
            raise ReqError(f"line {i}: expected `allow|deny <group:x|tag:x> -> <host|tag:x>:<ports> [note]`, got `{ln[:80]}`")
        kind, src, dst, ports, note = m.groups()
        if "-" in ports:
            raise ReqError(f"line {i}: list ports one by one (no ranges)")
        out.append({"id": f"r{i}", "kind": kind, "src": src, "dst": dst, "ports": [int(p) for p in ports.split(",")], "note": note})
    if not out:
        raise ReqError("no requirement lines")
    return out


def render(r: dict) -> str:
    return f"{r['kind']} {r['src']} -> {r['dst']}:{','.join(map(str, r['ports']))}" + (f" [{r['note']}]" if r.get("note") else "")


def vocabulary(env: dict) -> dict:
    groups = sorted({g for u in env["users"].values() for g in u["groups"]})
    tags = sorted({t for n in env["nodes"] if n["kind"] != "router" for t in n["role_tags"]})
    return {"groups": groups, "tags": tags, "hosts": sorted(env["hosts"])}


def check_vocab(r: dict, env: dict) -> str | None:
    v = vocabulary(env)
    if r["src"] not in v["groups"] + v["tags"]:
        return f"unknown source {r['src']}"
    if r["dst"] not in v["hosts"] + v["tags"]:
        return f"unknown destination {r['dst']}"
    return None


def src_nodes(env: dict, sel: str) -> list[dict]:
    if sel.startswith("group:"):
        users = {u for u, d in env["users"].items() if sel in d["groups"]}
        return [n for n in env["nodes"] if n["user"] in users]
    return [n for n in env["nodes"] if sel in n["tags"]]


def probes(env: dict, reqs: list[dict]) -> list[dict]:
    out = []
    for r in reqs:
        srcs = src_nodes(env, r["src"])[:2]
        if r["dst"] in env["hosts"]:
            h = env["hosts"][r["dst"]]
            dsts = [{"label": r["dst"], "ip": h["ip"], "node": None, "network": h["network"]}]
        else:
            dsts = [{"label": n["name"], "ip": n["ip"], "node": n["name"], "network": None}
                    for n in env["nodes"] if r["dst"] in n["tags"]][:2]
        if not srcs or not dsts:
            if r["kind"] == "allow":
                miss = r["src"] if not srcs else r["dst"]
                out.append({"id": f"{r['id']}-unresolved", "req": r["id"], "kind": "allow", "src": None, "dst_label": r["dst"],
                            "dst_ip": None, "dst_node": None, "network": None, "port": r["ports"][0], "unresolved": miss})
            continue
        for s in srcs:
            for d in dsts:
                for port in r["ports"]:
                    out.append({"id": f"{r['id']}:{s['name']}>{d['label']}:{port}", "req": r["id"], "kind": r["kind"],
                                "src": s["name"], "dst_label": d["label"], "dst_ip": d["ip"], "dst_node": d["node"],
                                "network": d["network"], "port": port})
    return out
