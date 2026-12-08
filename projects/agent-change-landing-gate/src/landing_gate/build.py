"""Builder model: the digest of a target is a hash of everything the build reads.

A nondeterministic construct folds the build environment into the hash, as a real
toolchain would embed the clock, the host or a moving registry tag. Building the same
tree in two environments and comparing digests is the reproducibility check.
"""
from __future__ import annotations

import hashlib
import re

from .graph import Graph, strip_comments

ENV_A = {"now": "2026-12-08T09:00:00Z", "host": "builder-a", "registry_day": "2026-12-08"}
ENV_B = {"now": "2026-12-09T14:30:00Z", "host": "builder-b", "registry_day": "2026-12-09"}

_RULES = [
    (re.compile(r"^var\s+\w+\s*=.*time\.Now\(", re.M), "now", "package-level variable initialised from time.Now()"),
    (re.compile(r"^var\s+\w+\s*=.*os\.Hostname\(", re.M), "host", "package-level variable initialised from os.Hostname()"),
    (re.compile(r"\$\(date", re.M), "now", "build step embeds the current date"),
]


def _line_of(src: str, pos: int) -> int:
    return src.count("\n", 0, pos) + 1


def nondeterminism(tree: dict[str, str], target: str) -> list[dict]:
    g = Graph(tree)
    found: list[dict] = []
    for d in g.closure(target):
        for p in sorted(tree):
            if p.startswith(d + "/") and "/" not in p[len(d) + 1:] and p.endswith(".go") and not p.endswith("_test.go"):
                for rx, key, why in _RULES:
                    for m in rx.finditer(tree[p]):
                        found.append({"file": p, "line": _line_of(tree[p], m.start()), "why": why, "env": key})
    df = tree.get("deploy/Dockerfile", "")
    for m in re.finditer(r"^FROM\s+(\S+)", df, re.M):
        if "@sha256:" not in m.group(1):
            found.append({"file": "deploy/Dockerfile", "line": _line_of(df, m.start()), "why": f"base image {m.group(1)} is a moving tag, not a digest", "env": "registry_day"})
    for rx, key, why in _RULES[2:]:
        for m in rx.finditer(df):
            found.append({"file": "deploy/Dockerfile", "line": _line_of(df, m.start()), "why": why, "env": key})
    return found


def digest(tree: dict[str, str], target: str, env: dict[str, str]) -> str:
    g = Graph(tree)
    h = hashlib.sha256()
    h.update(b"toolchain=go1.23.4;flags=-trimpath;CGO_ENABLED=0\n")
    for d in g.closure(target):
        for p in sorted(tree):
            if p.startswith(d + "/") and "/" not in p[len(d) + 1:] and p.endswith(".go") and not p.endswith("_test.go"):
                h.update(p.encode() + b"\0" + strip_comments(tree[p]).encode() + b"\0")
    for m in g.modules_of(target):
        h.update(f"{m}@{g.mods.get(m, '?')}\n".encode())
    h.update(tree.get("deploy/Dockerfile", "").encode())
    for n in nondeterminism(tree, target):
        h.update(f"{n['file']}:{n['line']}={env[n['env']]}\n".encode())
    return h.hexdigest()


def build_all(tree: dict[str, str]) -> dict[str, dict]:
    g = Graph(tree)
    out = {}
    for t in g.targets:
        a, b = digest(tree, t, ENV_A), digest(tree, t, ENV_B)
        out[t] = {"a": a, "b": b, "reproducible": a == b, "sources": nondeterminism(tree, t)}
    return out
