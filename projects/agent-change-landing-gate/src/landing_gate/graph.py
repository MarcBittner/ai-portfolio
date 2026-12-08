"""Import graph of the Go monorepo, parsed from source: which release targets does a change reach."""
from __future__ import annotations

import posixpath
import re
from functools import cache

from .repo import LICENSES

MODULE = "example.dev/mono"
_BLOCK = re.compile(r"import\s*\((.*?)\)", re.S)
_SINGLE = re.compile(r'^import\s+"([^"]+)"', re.M)
_STR = re.compile(r'"([^"]+)"')
_REQ = re.compile(r"^\s*([\w.\-/]+\.[\w.\-/]+)\s+v([\w.\-+]+)\s*$", re.M)


def requirements(go_mod: str) -> dict[str, str]:
    return {m: v for m, v in _REQ.findall(go_mod)}


def strip_comments(src: str) -> str:
    out = []
    for line in src.splitlines():
        line = re.sub(r"//.*$", "", line).rstrip()
        if line.strip():
            out.append(line)
    return "\n".join(out)


def imports(src: str) -> list[str]:
    found: list[str] = []
    for block in _BLOCK.findall(src):
        found += _STR.findall(block)
    found += _SINGLE.findall(src)
    return found


def module_of(imp: str, mods: dict[str, str]) -> str | None:
    best = None
    for m in set(mods) | set(LICENSES):
        if (imp == m or imp.startswith(m + "/")) and (best is None or len(m) > len(best)):
            best = m
    return best


def go_files(tree: dict[str, str], include_tests: bool = False) -> list[str]:
    return sorted(p for p, c in tree.items() if p.endswith(".go") and c is not None and (include_tests or not p.endswith("_test.go")))


class Graph:
    def __init__(self, tree: dict[str, str]):
        self.tree = tree
        self.mods = requirements(tree.get("go.mod", ""))
        self.local: dict[str, set[str]] = {}
        self.third: dict[str, set[str]] = {}
        for p in go_files(tree):
            d = posixpath.dirname(p)
            self.local.setdefault(d, set())
            self.third.setdefault(d, set())
            for imp in imports(tree[p]):
                if imp.startswith(MODULE + "/"):
                    self.local[d].add(imp[len(MODULE) + 1:])
                else:
                    m = module_of(imp, self.mods)
                    if m:
                        self.third[d].add(m)

    @property
    def targets(self) -> list[str]:
        return sorted(d for d in self.local if d.startswith("cmd/"))

    @cache  # noqa: B019
    def closure(self, target: str) -> tuple[str, ...]:
        seen: list[str] = []
        stack = [target]
        while stack:
            d = stack.pop()
            if d in seen:
                continue
            seen.append(d)
            stack += sorted(self.local.get(d, ()))
        return tuple(sorted(seen))

    def modules_of(self, target: str) -> list[str]:
        out: set[str] = set()
        for d in self.closure(target):
            out |= self.third.get(d, set())
        return sorted(out)


def affected_targets(base: dict[str, str], new: dict[str, str]) -> list[str]:
    g_old, g_new = Graph(base), Graph(new)
    changed = {p for p in set(base) | set(new) if base.get(p) != new.get(p)}
    hit: set[str] = set()
    for t in sorted(set(g_old.targets) | set(g_new.targets)):
        clo = set(g_old.closure(t)) | set(g_new.closure(t))
        for p in changed:
            if p.endswith(".go") and not p.endswith("_test.go") and posixpath.dirname(p) in clo:
                hit.add(t)
            if p == "deploy/Dockerfile":
                hit.add(t)
            if p == "go.mod":
                for m in set(g_old.mods) | set(g_new.mods):
                    if g_old.mods.get(m) != g_new.mods.get(m) and (m in g_old.modules_of(t) or m in g_new.modules_of(t)):
                        hit.add(t)
    return sorted(hit)
