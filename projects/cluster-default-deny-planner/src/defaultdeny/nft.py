"""Reads the part of the nftables language that host firewalls use, and follows new IPv4 connections through the input rules.

Anything outside that part is refused by line. A guess about a rule would make the answer worthless.
"""
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from .faults import Bad
from .spans import EVERY_ADDRESS, EVERY_PORT, Spans, address, both, minus, outside, port, spans

TOKEN = re.compile(r'[ \t]+|#[^\n]*|\\\n|(?P<t>\n|"[^"\n]*"|[{};,=]|!=|@?\$?[\w./:*-]+)')
SERVICES = {"ssh": "22", "http": "80", "https": "443", "nfs": "2049", "sunrpc": "111", "domain": "53", "ntp": "123"}
PRIORITIES = {"raw": -300, "mangle": -150, "dstnat": -100, "filter": 0, "security": 50, "srcnat": 100}
PROTOCOLS = {"tcp", "udp", "icmp"}
MAX_RULES, MAX_STEPS, MAX_DEPTH = 600, 60_000, 16
STATES = {"new", "established", "related", "invalid", "untracked"}


@dataclass(frozen=True)
class Box:
    """New connections of one protocol from these addresses to these ports, over one interface."""
    src: Spans
    ports: Spans
    proto: str
    iface: str

    def empty(self) -> bool:
        return not self.src or not self.ports


@dataclass(frozen=True)
class Test:
    """One condition of a rule. `split` gives the part of a box that meets it and the parts that do not."""
    kind: str
    want: object
    negated: bool = False


@dataclass
class Rule:
    line: int
    text: str
    tests: list[Test]
    verdict: str | None = None
    target: str | None = None


@dataclass
class Chain:
    name: str
    line: int
    hook: str | None = None
    priority: int = 0
    policy: str = "accept"
    policy_line: int = 0
    rules: list[Rule] = field(default_factory=list)


@dataclass(frozen=True)
class End:
    """Where a part of the traffic ended: accepted or dropped, by which line."""
    box: Box
    accepted: bool
    line: int
    path: tuple[int, ...]


@dataclass
class Ruleset:
    tables: list[dict[str, Chain]]
    lines: list[str]
    interfaces: dict[str, int]

    def base(self) -> list[tuple[Chain, dict[str, Chain]]]:
        found = [(c, t) for t in self.tables for c in t.values() if c.hook == "input"]
        return sorted(found, key=lambda x: x[0].priority)


class Reader:
    def __init__(self, text: str):
        self.tokens: list[tuple[str, int]] = []
        at, line = 0, 1
        while at < len(text):
            m = TOKEN.match(text, at)
            if not m:
                raise Bad(line, f"This character is not expected here: {text[at]!r}.")
            if m["t"]:
                self.tokens.append((m["t"], line))
            line += m[0].count("\n")
            at = m.end()
        self.tokens.append(("", line))
        self.i = 0
        self.lines = text.split("\n")
        self.defined: dict[str, list[str]] = {}
        self.sets: dict[str, Spans] = {}
        self.interfaces: dict[str, int] = {}
        self.rules = 0

    @property
    def line(self) -> int:
        return self.tokens[self.i][1]

    def peek(self) -> str:
        return self.tokens[self.i][0]

    def take(self) -> str:
        t = self.tokens[self.i][0]
        if not t:
            raise Bad(self.line, "The file ends in the middle of a block. A closing bracket is missing.")
        self.i += 1
        return t

    def skip(self, what: tuple[str, ...] = ("\n", ";")) -> None:
        while self.peek() in what:
            self.i += 1

    def need(self, want: str) -> None:
        self.skip(("\n",)) if want in "{}" else None
        line, got = self.line, self.take()
        if got != want:
            raise Bad(line, f'Expected "{want}", found "{got.strip() or "end of line"}".')

    def word(self, what: str) -> str:
        line, got = self.line, self.take()
        if not re.fullmatch(r"[A-Za-z_][\w.-]*", got):
            raise Bad(line, f'Expected {what}, found "{got.strip() or "end of line"}".')
        return got

    def values(self) -> list[str]:
        """One value, a bracketed list, or a defined name, as plain words."""
        line, t = self.line, self.take()
        if t == "{":
            out: list[str] = []
            while True:
                self.skip(("\n", ","))
                if self.peek() == "}":
                    self.take()
                    return out
                if self.peek() == "{":
                    raise Bad(self.line, "A list inside a list is not read here.")
                out += self.values()
        if t.startswith("$"):
            if t[1:] not in self.defined:
                raise Bad(line, f'"{t}" is not defined above this line.')
            return self.defined[t[1:]]
        if t in "\n;}=,":
            raise Bad(line, "A value is missing here.")
        return [t.strip('"')]

    def many(self, read: Callable[[str], tuple[int, int]], what: str) -> tuple[Spans, bool]:
        line, negated = self.line, False
        if self.peek() in ("!=", "=", "=="):
            negated = self.take() == "!="
        if self.peek().startswith("@"):
            name = self.take()[1:]
            if name not in self.sets:
                raise Bad(line, f'The set "@{name}" is not written above this line.')
            return self.sets[name], negated
        out = []
        for v in self.values():
            try:
                out.append(read(SERVICES.get(v, v)))
            except ValueError:
                raise Bad(line, f'"{v}" is not {what}.') from None
        return spans(out), negated

    def file(self) -> Ruleset:
        tables = []
        self.skip()
        while self.peek():
            line, t = self.line, self.take()
            if t == "flush" or t == "define":
                if t == "define":
                    self.define()
                elif self.take() != "ruleset":
                    raise Bad(line, 'Only "flush ruleset" is read here.')
            elif t == "table":
                family = self.word("a table family")
                self.word("a table name")
                if family not in ("inet", "ip", "ip6"):
                    raise Bad(line, f'Tables of the family "{family}" are not read here. Use inet or ip.')
                found = self.table()
                if family != "ip6":
                    tables.append(found)
            else:
                raise Bad(line, f'"{t}" is not read here. This tool reads flush ruleset, define and table blocks.')
            self.skip()
        if not any(c.hook == "input" for t in tables for c in t.values()):
            raise Bad(1, 'No chain with "type filter hook input" was found, so these rules stop nothing.')
        return Ruleset(tables, self.lines, self.interfaces)

    def define(self) -> None:
        name = self.word("a name")
        self.need("=")
        self.defined[name] = self.values()

    def table(self) -> dict[str, Chain]:
        self.need("{")
        self.sets = {}
        chains: dict[str, Chain] = {}
        while True:
            self.skip()
            line, t = self.line, self.take()
            if t == "}":
                break
            if t == "define":
                self.define()
            elif t == "set":
                self.a_set()
            elif t == "chain":
                name = self.word("a chain name")
                if name in chains:
                    raise Bad(line, f'The chain "{name}" is written twice. Put its rules in one block.')
                chains[name] = self.chain(name, line)
            else:
                raise Bad(line, f'"{t}" is not read inside a table. This tool reads sets and chains.')
        for c in chains.values():
            for r in c.rules:
                if r.target and r.target not in chains:
                    raise Bad(r.line, f'There is no chain "{r.target}" in this table.')
                if r.target and chains[r.target].hook:
                    raise Bad(r.line, f'"{r.target}" is hooked to the kernel, so a rule cannot jump to it.')
        return chains

    def a_set(self) -> None:
        name = self.word("a set name")
        self.need("{")
        kind, found = None, spans([])
        while True:
            self.skip()
            line, t = self.line, self.take()
            if t == "}":
                break
            if t == "type":
                kind = self.word("a type")
                if kind not in ("ipv4_addr", "ipv6_addr", "inet_service"):
                    raise Bad(line, f'Sets of the type "{kind}" are not read here.')
            elif t == "elements":
                if not kind:
                    raise Bad(line, "The type of the set must stand above its elements.")
                self.need("=")
                if kind == "ipv6_addr":
                    self.values()
                else:
                    found, _ = self.many(*((address, "an IPv4 address or network") if kind == "ipv4_addr" else (port, "a port")))
            elif t in ("flags", "auto-merge", "comment"):
                while self.peek() not in ("\n", ";", "}"):
                    if self.take() in ("timeout", "dynamic"):
                        raise Bad(line, "Sets that change while they are loaded are not read here.")
            else:
                raise Bad(line, f'"{t}" is not read inside a set.')
        self.sets[name] = found

    def chain(self, name: str, line: int) -> Chain:
        c = Chain(name, line)
        self.need("{")
        while True:
            self.skip()
            at, t = self.line, self.peek()
            if t in ("}", ""):
                self.take()
                return c
            if t == "type":
                self.take()
                kind = self.word("filter")
                self.need("hook")
                c.hook = self.word("a hook")
                self.need("priority")
                c.priority = self.priority()
                c.policy_line = at
                if kind != "filter" and c.hook in ("input", "prerouting"):
                    raise Bad(at, f'Chains of the type "{kind}" change packets before the input rules, so they are not read here.')
                if c.hook == "prerouting":
                    raise Bad(at, "Only input rules are followed here. A prerouting chain could drop packets before them.")
            elif t == "policy":
                self.take()
                c.policy, c.policy_line = self.word("accept or drop"), at
                if c.policy not in ("accept", "drop"):
                    raise Bad(at, 'The policy is "accept" or "drop".')
                if c.hook == "output" and c.policy == "drop":
                    raise Bad(at, "Only input rules are followed here. With output set to drop the answer would be wrong.")
            else:
                self.rules += 1
                if self.rules > MAX_RULES:
                    raise Bad(at, f"This file has more than {MAX_RULES} rules.")
                rule = self.rule()
                if c.hook == "output" and rule.verdict in ("drop", "reject"):
                    raise Bad(at, "Only input rules are followed here. This output rule could stop a connection.")
                c.rules.append(rule)

    def priority(self) -> int:
        line, t = self.line, self.take()
        base = PRIORITIES.get(t)
        if base is None:
            if not re.fullmatch(r"-?\d{1,6}", t):
                raise Bad(line, f'"{t}" is not a priority.')
            base = int(t)
        if self.peek() in ("+", "-"):
            sign = -1 if self.take() == "-" else 1
            base += sign * int(self.take())
        return base

    def rule(self) -> Rule:
        line = self.line
        r = Rule(line, self.lines[line - 1].strip(), [])
        limited = 0
        while self.peek() not in ("\n", ";", "}", ""):
            at, t = self.line, self.take()
            if r.verdict:
                if t == "comment":
                    self.take()
                    continue
                if r.verdict == "reject" and t == "with":
                    while self.peek() not in ("\n", ";", "}", "", "comment"):
                        self.take()
                    continue
                raise Bad(at, f'"{t}" stands after the verdict, where it has no effect.')
            if t in ("accept", "drop", "reject", "return"):
                r.verdict = t
                if limited:
                    raise Bad(at, "This rule decides by how fast packets arrive. What happens to one connection cannot be said.")
            elif t in ("jump", "goto"):
                r.verdict, r.target = t, self.word("a chain name")
                if limited:
                    raise Bad(at, "This rule decides by how fast packets arrive. What happens to one connection cannot be said.")
            elif t == "counter":
                while self.peek() in ("packets", "bytes"):
                    self.take(), self.take()
            elif t == "comment":
                self.take()
            elif t == "log":
                while self.peek() in ("prefix", "level", "group", "flags"):
                    self.take(), self.take()
            elif t == "limit":
                limited = at
                if self.peek() == "name":
                    raise Bad(at, "Named limits are not read here.")
                self.need("rate")
                if self.peek() == "over":
                    self.take()
                self.take()
                if self.peek() == "burst":
                    self.take(), self.take(), self.take()
            else:
                r.tests += self.test(t, at)
        if self.peek() == "}":
            raise Bad(self.line, 'nft wants a new line or ";" between a rule and the closing bracket.')
        return r

    def test(self, t: str, at: int) -> list[Test]:
        if t == "ct":
            if self.take() != "state":
                raise Bad(at, 'Of the connection tracking tests only "ct state" is read here.')
            negated = self.peek() == "!=" and bool(self.take())
            found = set(self.values())
            while self.peek() == ",":
                self.take()
                found |= set(self.values())
            if found - STATES:
                raise Bad(at, f'"{sorted(found - STATES)[0]}" is not a connection state.')
            return [Test("state", "new" in found, negated)]
        if t in ("iif", "iifname") or t == "meta" and self.peek() in ("iif", "iifname"):
            if t == "meta":
                self.take()
            negated = self.peek() == "!=" and bool(self.take())
            names = frozenset(self.values())
            for n in names - {"lo"}:
                self.interfaces.setdefault(n, at)
            return [Test("iface", names, negated)]
        if t == "ip":
            what = self.take()
            if what in ("saddr", "daddr"):
                found, negated = self.many(address, "an IPv4 address or network")
                return [Test(what, found, negated)]
            if what == "protocol":
                return [self.protocol(at)]
            raise Bad(at, f'"ip {what}" is not read here.')
        if t == "ip6":
            self.take(), self.many(lambda v: (0, 0), "an address")
            return [Test("never", None)]
        if t == "meta":
            what = self.take()
            if what == "l4proto":
                return [self.protocol(at)]
            if what == "nfproto":
                return [Test("always" if self.take() == "ipv4" else "never", None)]
            raise Bad(at, f'"meta {what}" is not read here.')
        if t in ("tcp", "udp", "th"):
            what = self.take()
            if what == "sport":
                raise Bad(at, "Source ports are chosen by the sender, so a rule that trusts one is not followed here.")
            if what != "dport":
                raise Bad(at, f'"{t} {what}" is not read here.')
            found, negated = self.many(port, "a port")
            of = frozenset(("tcp", "udp")) if t == "th" else frozenset((t,))
            return [Test("proto", of), Test("dport", found, negated)]
        if t in ("icmp", "icmpv6"):
            self.take(), self.values()
            return [Test("proto", frozenset(("icmp",) if t == "icmp" else ()))]
        raise Bad(at, f'"{t}" is not read here. The rule may matter, so the file is not judged without it.')

    def protocol(self, at: int) -> Test:
        negated = self.peek() == "!=" and bool(self.take())
        return Test("proto", frozenset(self.values()), negated)


def read_rules(text: str) -> Ruleset:
    return Reader(text).file()


def _split(box: Box, t: Test, host: int) -> tuple[Box | None, list[Box]]:
    if t.kind in ("saddr", "dport"):
        whole = box.src if t.kind == "saddr" else box.ports
        want = outside(t.want, 0, 2**32 - 1 if t.kind == "saddr" else 65535) if t.negated else t.want
        part = "src" if t.kind == "saddr" else "ports"
        hit, miss = replace(box, **{part: both(whole, want)}), replace(box, **{part: minus(whole, want)})
        return (None if hit.empty() else hit), ([] if miss.empty() else [miss])
    true = {
        "state": lambda: t.want, "iface": lambda: box.iface in t.want or any(w.endswith("*") and box.iface.startswith(w[:-1]) for w in t.want),
        "daddr": lambda: bool(both(((host, host),), t.want)), "proto": lambda: box.proto in t.want,
        "always": lambda: True, "never": lambda: False,
    }[t.kind]()
    return (box, []) if true != t.negated else (None, [box])


class Follower:
    def __init__(self, host: int):
        self.host, self.steps = host, 0

    def chain(self, c: Chain, chains: dict[str, Chain], boxes: list[tuple[Box, tuple[int, ...]]], depth: int):
        """Gives what ended in this chain, and what fell out of its end."""
        if depth > MAX_DEPTH:
            raise Bad(c.line, "The chains jump in a circle or too deep. The kernel refuses this file.")
        ends: list[End] = []
        out: list[tuple[Box, tuple[int, ...]]] = []
        for r in c.rules:
            rest: list[tuple[Box, tuple[int, ...]]] = []
            hits: list[tuple[Box, tuple[int, ...]]] = []
            for box, path in boxes:
                self.steps += 1
                if self.steps > MAX_STEPS:
                    raise Bad(r.line, "These rules split the traffic into too many parts to follow.")
                hit: Box | None = box
                for t in r.tests:
                    hit, missed = _split(hit, t, self.host)
                    rest += [(m, path) for m in missed]
                    if hit is None:
                        break
                if hit is not None:
                    hits.append((hit, (*path, r.line)))
            boxes = rest
            if r.verdict in ("accept", "drop", "reject"):
                ends += [End(b, r.verdict == "accept", r.line, p) for b, p in hits]
            elif r.verdict == "return":
                out += hits
            elif r.verdict in ("jump", "goto"):
                found, back = self.chain(chains[r.target], chains, hits, depth + 1)
                ends += found
                if r.verdict == "jump":
                    boxes = boxes + back
                else:
                    out += back
            else:
                boxes = boxes + [(b, p[:-1]) for b, p in hits]
            if not boxes:
                break
        return ends, out + boxes


def follow(rules: Ruleset, host: int, box: Box) -> list[End]:
    """Every part of the box ends in exactly one place. Several input chains must all accept."""
    f = Follower(host)
    live = [End(box, True, 0, ())]
    dropped: list[End] = []
    for base, chains in rules.base():
        ends, left = f.chain(base, chains, [(e.box, e.path) for e in live], 1)
        ends += [End(b, base.policy == "accept", base.policy_line, (*p, base.policy_line)) for b, p in left]
        dropped += [e for e in ends if not e.accepted]
        live = [e for e in ends if e.accepted]
    return live + dropped


def everything(proto: str, iface: str) -> Box:
    return Box(EVERY_ADDRESS, EVERY_PORT if proto != "icmp" else ((0, 0),), proto, iface)
