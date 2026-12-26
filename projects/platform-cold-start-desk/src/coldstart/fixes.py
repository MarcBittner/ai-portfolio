"""Changes that open a loop: which ones there are, what each gives up, and the edit it makes in the files."""
import difflib
import heapq
import re
import time
from dataclasses import dataclass
from itertools import count
from math import inf

import yaml

from .clock import loops, play, to_cut
from .files import N, Platform, Refused
from .rules import CSI_SECRETS, Changes, Need, needs

AREAS = {"exempt": "security", "ignore": "security", "direct": "egress", "move": "registry", "secret": "secrets", "nowait": "discovery"}
SEARCH_SECONDS = 1.5
GREEDY_SECONDS = 6.0


@dataclass(frozen=True, order=True)
class Fix:
    kind: str
    a: str
    b: str = ""

    @property
    def id(self) -> str:
        return f"{self.kind}|{self.a}|{self.b}"


def parse_fix(text: str) -> Fix:
    kind, _, rest = text.partition("|")
    a, _, b = rest.partition("|")
    if kind not in AREAS or not a:
        raise Refused("One of the chosen changes is not known.")
    return Fix(kind, a, b)


def describe(f: Fix, boot_host: str) -> dict:
    title, gives_up, also = {
        "exempt": (f"Let namespace {f.b} start without {f.a}", f"New pods in {f.b} are no longer checked, on any day.",
                   f"Watch who may write to {f.b}, for example with a check in the pipeline."),
        "ignore": (f"Let every pod start when {f.a} is down", "Whoever takes the checker down can start any image, in every namespace it covers.",
                   "Alert when the checker has no ready pod."),
        "direct": (f"Let nodes reach {f.a} without the proxy", f"Pulls from {f.a} no longer go through the egress rules and their log.",
                   f"Open the firewall from the nodes to {f.a} only."),
        "move": (f"Pull {f.a}'s image from {boot_host}", f"One more registry to keep patched: {boot_host}.", f"Copy the image to {boot_host} on each release."),
        "secret": (f"Give {f.a} a plain Secret to start with", "This secret is then also kept in the cluster's own store.",
                   f"Create the Secret {f.b}-boot in the same namespace, and change it on the same days as the original."),
        "nowait": (f"Drop the init container {f.b} from {f.a}", "Nothing holds the program back, so it has to try again by itself.",
                   f"Test that {f.a} starts while the other side is down."),
    }[f.kind]
    return {"id": f.id, "kind": f.kind, "title": title, "gives_up": gives_up, "also": also, "area": AREAS[f.kind]}


def changes(fixes) -> Changes:
    sets = {k: frozenset() for k in ("exempt", "ignore", "direct", "moved", "boot_secret", "no_wait")}
    names = {"exempt": "exempt", "ignore": "ignore", "direct": "direct", "move": "moved", "secret": "boot_secret", "nowait": "no_wait"}
    for f in fixes:
        sets[names[f.kind]] |= {f.a if f.kind in ("ignore", "direct") else (f.a, f.b)}
    return Changes(**sets)


def for_need(p: Platform, n: Need, boot_host: str) -> list[Fix]:
    k = n.fix_key
    if n.rule == "admission":
        return [Fix("exempt", k[0], k[1]), Fix("ignore", k[0])]
    if n.rule == "image":
        return [Fix("move", k[0], k[1])] if boot_host else []
    if n.rule == "proxy":
        host, who = k
        direct = [Fix("direct", host)] if _can_go_direct(p) else []
        return direct + ([Fix("move", who, host)] if boot_host and host != boot_host else [])
    if n.rule == "secret" or n.rule == "dns" and n.phase == "mount":
        return [Fix("secret", k[0], k[1])]
    if n.rule in ("wait", "dns"):
        flow = p.workloads[k[0]].pod.get("initContainers").node.flow_style
        return [] if flow else [Fix("nowait", k[0], k[1])]
    # There is no change for a disk, a device or the pod network: those have to be solved by hand.
    return []


def _can_go_direct(p: Platform) -> bool:
    return all(re.search(r"NO_PROXY=", f.node.v, re.IGNORECASE) or f.node.node.style == "|" for f in p.node_files)


@dataclass
class State:
    fixes: frozenset
    ready: dict
    steps: dict
    loops: list
    outside: list


def look(p: Platform, fixes, seconds: dict, hard: frozenset, boot_host: str) -> State:
    all_needs, outside = needs(p, changes(fixes), hard, boot_host)
    ready, steps = play(list(p.workloads), all_needs, seconds)
    return State(frozenset(fixes), ready, steps, loops(all_needs, ready), outside)


def options(p: Platform, links: list[Need], boot_host: str) -> list[Fix]:
    return sorted({f for n in links for f in for_need(p, n, boot_host)})


def search(p: Platform, start: State, allowed: set[str], days: dict[str, float], seconds: dict, hard: frozenset, boot_host: str) -> tuple[list[State], bool]:
    """All sets of allowed changes that open every loop, cheapest first. One loop at a time: an opened link can show the next."""
    found, seen, order = [], {start.fixes}, count()
    todo, until = [(0.0, 0, 0, start)], time.monotonic() + SEARCH_SECONDS
    while todo:
        if time.monotonic() > until or len(found) >= 200:
            return found or _greedy(p, start, allowed, days, seconds, hard, boot_host), True
        cost, _, _, s = heapq.heappop(todo)
        if not s.loops:
            found.append(s)
            continue
        for f in options(p, min((to_cut(x) for x in s.loops), key=len), boot_host):
            wider = f.kind == "ignore" and any(x.kind == "exempt" and x.a == f.a for x in s.fixes)
            nxt = s.fixes | {f}
            if f.kind not in allowed or wider or nxt in seen:
                continue
            seen.add(nxt)
            state = look(p, nxt, seconds, hard, boot_host)
            heapq.heappush(todo, (cost + days[f.kind], len(state.loops), next(order), state))
    return found, False


def _greedy(p: Platform, s: State, allowed: set[str], days: dict[str, float], seconds: dict, hard: frozenset, boot_host: str) -> list[State]:
    """One set that works, for files too large to try all: at each step the change that frees the most for its days."""
    until = time.monotonic() + GREEDY_SECONDS
    while s.loops and time.monotonic() < until:
        cuts = [f for f in options(p, to_cut(s.loops[0]), boot_host) if f.kind in allowed and f not in s.fixes]
        tries = [(look(p, s.fixes | {f}, seconds, hard, boot_host), days[f.kind]) for f in cuts]
        if not tries:
            return []
        s = min(tries, key=lambda x: (sum(len(y["members"]) for y in x[0].loops), x[1]))[0]
    return [] if s.loops else [s]


def _dump(value, col: int) -> str:
    text = yaml.safe_dump(value, sort_keys=False, default_flow_style=False, width=1000).rstrip("\n")
    return text.replace("\n", "\n" + " " * col)


class Editor:
    """Collects small text edits, so comments and order in the files stay as they are."""

    def __init__(self, text: str):
        self.text, self.edits = text, []
        self.starts = [0]
        for m in re.finditer(r"\r\n|\n|\r|\x85|\u2028|\u2029", text):
            self.starts.append(m.end())
        self.lines = text.splitlines(keepends=True)

    def at(self, mark) -> int:
        return self.starts[mark.line] + mark.column

    def end_line(self, node) -> int:
        """First line after a block, without the blank lines and comments that belong to what follows."""
        line = node.end_mark.line + (1 if node.end_mark.column > 0 and node.end_mark.line >= len(self.starts) - 1 else 0)
        if not isinstance(node, yaml.CollectionNode) or node.flow_style:
            return node.end_mark.line + 1
        while line > node.start_mark.line + 1 and (not (s := self.lines[line - 1].strip() if line <= len(self.lines) else "") or s.startswith("#")):
            line -= 1
        return line

    def put(self, a: int, b: int, new: str):
        self.edits.append((a, b, new))

    def entry(self, parent: N, key: str, value, rename: str = ""):
        """Sets one key of a mapping, in block or in {flow} style."""
        node, name = parent.node, rename or key
        pair = next(((k, v) for k, v in node.value if k.value == key), None)
        if node.flow_style:
            new = f"{name}: {yaml.safe_dump(value, default_flow_style=True, width=100000).removesuffix(chr(10)).removesuffix('...').strip()}"
            if pair:
                self.put(self.at(pair[0].start_mark), self.at(pair[1].end_mark), new)
            else:
                self.put(self.at(node.start_mark) + 1, self.at(node.start_mark) + 1, new + ", ")
            return
        first = node.value[0][0].start_mark
        new = _dump({name: value}, first.column)
        if not pair:
            self.put(self.at(first), self.at(first), new + "\n" + " " * first.column)
        elif isinstance(pair[1], yaml.CollectionNode) and not pair[1].flow_style:
            end = self.end_line(pair[1])
            stop = self.starts[end] if end < len(self.starts) else len(self.text)
            self.put(self.at(pair[0].start_mark), stop, new + "\n")
        else:
            self.put(self.at(pair[0].start_mark), self.at(pair[1].end_mark), new)

    def drop_items(self, parent: N, key: str, drop: list[N]):
        k, seq = next((k, v) for k, v in parent.node.value if k.value == key)
        if len(drop) == len(seq.value):
            spans = [(k.start_mark.line, self.end_line(seq))]
        else:
            spans = [(d.node.start_mark.line, self.end_line(d.node)) for d in drop]
        for a, b in spans:
            self.put(self.starts[a], self.starts[b] if b < len(self.starts) else len(self.text), "")

    def result(self) -> str:
        out = self.text
        for a, b, new in sorted(self.edits, reverse=True):
            out = out[:a] + new + out[b:]
        return out


def patch(p: Platform, fixes, boot_host: str) -> str:
    ed = Editor(p.text)
    exempt, drop = {}, {}
    for f in sorted(fixes):
        if f.kind == "exempt":
            exempt.setdefault(f.a, []).append(f.b)
        elif f.kind == "ignore":
            for h in p.webhooks:
                if h.id == f.a:
                    ed.entry(h.node, "failurePolicy", "Ignore")
        elif f.kind == "move":
            for c in p.workloads[f.a].containers:
                if c.host == f.b:
                    path = c.image.v.removeprefix(f.b + "/") if "/" in c.image.v else "library/" + c.image.v
                    ed.entry(c.node, "image", f"{boot_host}/{path}")
        elif f.kind == "secret":
            for v in p.workloads[f.a].pod.list("volumes"):
                if v.text("csi", "driver") == CSI_SECRETS and v.text("csi", "volumeAttributes", "secretProviderClass") == f.b:
                    ed.entry(v, "csi", {"secretName": f"{f.b}-boot"}, rename="secret")
        elif f.kind == "nowait":
            drop.setdefault(f.a, []).append(f.b)
    for hook, names in exempt.items():
        for h in p.webhooks:
            if h.id != hook:
                continue
            picks = [dict(e) for e in h.node.map("namespaceSelector").get("matchExpressions") or []]
            mine = next((e for e in picks if e.get("key") == "kubernetes.io/metadata.name" and e.get("operator") == "NotIn"), None)
            if mine:
                mine["values"] = [*mine["values"], *names]
            else:
                picks.append({"key": "kubernetes.io/metadata.name", "operator": "NotIn", "values": names})
            ed.entry(h.node, "namespaceSelector", h.node.map("namespaceSelector") | {"matchExpressions": picks})
    for who, names in drop.items():
        pod = p.workloads[who].pod
        ed.drop_items(pod, "initContainers", [c for c in pod.list("initContainers") if c.text("name") in names])
    if direct := sorted(f.a for f in fixes if f.kind == "direct"):
        for f in p.node_files:
            _go_direct(ed, f.node, ",".join(direct))
    return ed.result()


def _go_direct(ed: Editor, content: N, hosts: str):
    a, b = ed.at(content.node.start_mark), ed.at(content.node.end_mark)
    block = ed.text[a:b]
    hits = list(re.finditer(r"NO_PROXY=([^\"'\s]*)", block, re.IGNORECASE))
    for m in hits:
        ed.put(a + m.end(), a + m.end(), ("," if m[1] else "") + hosts)
    if not hits:
        m = re.search(r"^([ \t]*).*HTTPS_PROXY=.*$", block, re.IGNORECASE | re.MULTILINE)
        ed.put(a + m.end(), a + m.end(), f'\n{m[1]}Environment="NO_PROXY={hosts}"')


def diff(old: str, new: str) -> str:
    return "\n".join(difflib.unified_diff(old.splitlines(), new.splitlines(), "platform.yaml (now)", "platform.yaml (changed)", lineterm="", n=2))


def finish(ready: dict[str, float]) -> float:
    return max(ready.values(), default=inf)


def without_ignored(fixes) -> frozenset:
    fixes = frozenset(fixes)
    wide = {f.a for f in fixes if f.kind == "ignore"}
    return frozenset(f for f in fixes if f.kind != "exempt" or f.a not in wide)


__all__ = ["Fix", "State", "describe", "diff", "finish", "look", "options", "parse_fix", "patch", "search", "without_ignored"]
