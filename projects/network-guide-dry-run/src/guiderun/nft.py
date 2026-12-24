"""The part of nftables that setup guides use: tables, base chains and rules, for IPv4 packets."""
import ipaddress
import re
import shlex
from dataclasses import dataclass, field

PRIORITY = {"raw": -300, "mangle": -150, "dstnat": -100, "filter": 0, "security": 50, "srcnat": 100}
HOOKS = ("prerouting", "input", "forward", "output", "postrouting")
SERVICES = {"ssh": 22, "http": 80, "https": 443, "domain": 53, "smtp": 25, "ntp": 123}


class NftError(Exception):
    """nft itself would refuse this."""


class Unmodelled(Exception):
    """nft may accept this, the model does not know it."""


@dataclass
class Verdict:
    ok: bool
    why: str | None = None
    nat: str | None = None
    near: list = field(default_factory=list)  # rules passed over, each with the test that did not fit
    chain: tuple | None = None  # the chain that dropped it by policy: family, table, name


@dataclass
class Chain:
    name: str
    kind: str | None = None
    hook: str | None = None
    priority: int = 0
    policy: str = "accept"
    rules: list = field(default_factory=list)


def tokens(text):
    lexer = shlex.shlex(text, posix=True, punctuation_chars="{};,")
    lexer.whitespace_split = True
    lexer.commenters = "#"
    try:
        out = []
        for t in lexer:
            out += list(t) if set(t) <= set("{};,") else [t]
        return out
    except ValueError:
        raise NftError("Error: syntax error, unexpected end of line") from None


def _match_net(text):
    try:
        return ipaddress.ip_network(text, strict=False)
    except ValueError:
        raise NftError(f"Error: Could not resolve hostname: {text}") from None


def _values(t, i):
    """A single value or a set in braces. Returns the values and the next position."""
    if i < len(t) and t[i] == "{":
        end = t.index("}", i) if "}" in t[i:] else None
        if end is None:
            raise NftError("Error: syntax error, unexpected end of line")
        return [x for x in t[i + 1:end] if x != ","], end + 1
    if i >= len(t) or t[i] in ";}":
        raise NftError("Error: syntax error, unexpected newline")
    out, i = [t[i]], i + 1
    while i + 1 < len(t) and t[i] == ",":
        out.append(t[i + 1])
        i += 2
    return out, i


def _port(text):
    a, _, b = text.partition("-")
    try:
        lo, hi = (SERVICES.get(x) or int(x) for x in (a, b or a))
    except ValueError:
        raise NftError("Error: Could not resolve service: Servname not found in nss services") from None
    if not 0 <= lo <= hi <= 65535:
        raise NftError("Error: Service out of range")
    return lo, hi


def parse_rule(t, devices):
    """Turn rule words into a list of tests and one verdict."""
    tests, verdict, i = [], None, 0
    while i < len(t):
        w, rest = t[i], t[i + 1:i + 3]
        negate = 0
        if w in ("iifname", "oifname", "iif", "oif"):
            negate = rest[:1] == ["!="]
            names, i = _values(t, i + 1 + negate)
            for n in names:
                if w in ("iif", "oif") and n != "lo" and n not in devices:
                    raise NftError("Error: Interface does not exist")
            tests.append(("in" if w[0] == "i" else "out", names, negate))
        elif w == "ip" and rest[:1] and rest[0] in ("saddr", "daddr"):
            negate = rest[1:2] == ["!="]
            nets, i = _values(t, i + 2 + negate)
            tests.append((rest[0], [_match_net(n) for n in nets], negate))
        elif (w == "ip" and rest[:1] == ["protocol"]) or (w == "meta" and rest[:1] == ["l4proto"]):
            protos, i = _values(t, i + 2)
            tests.append(("proto", protos, False))
        elif w in ("tcp", "udp") and rest[:1] == ["dport"]:
            negate = rest[1:2] == ["!="]
            ports, i = _values(t, i + 2 + negate)
            tests += [("proto", [w], False), ("dport", [_port(p) for p in ports], negate)]
        elif w == "icmp" and rest[:1] == ["type"]:
            kinds, i = _values(t, i + 2)
            tests += [("proto", ["icmp"], False), ("icmp", kinds, False)]
        elif w == "ct" and rest[:1] == ["state"]:
            states, i = _values(t, i + 2)
            if set(states) - {"new", "established", "related", "invalid", "untracked"}:
                raise NftError("Error: syntax error, unexpected string")
            tests.append(("ct", states, False))
        elif w == "counter":
            i += 1
        elif w == "log":
            i += 3 if rest[:1] == ["prefix"] else 1
        elif w == "comment":
            i += 2
        elif w in ("accept", "drop", "masquerade") or (w == "reject" and len(t) == i + 1):
            verdict, i = (w, None), i + 1
        elif w == "snat" and rest[:1] == ["to"]:
            if len(rest) < 2:
                raise NftError("Error: syntax error, unexpected newline")
            verdict, i = ("snat", rest[1]), i + 3
        elif w in ("tcp", "udp", "ip", "icmp", "ct", "meta") and rest[:1] and rest[0] in ("port", "source", "dest", "states"):
            raise NftError("Error: syntax error, unexpected string")
        else:
            raise Unmodelled(f"the rule part \"{' '.join(t[i:i + 3])}\"")
        if verdict and i < len(t) and t[i] != "comment":
            raise NftError("Error: syntax error, unexpected string, expecting end of file or newline or semicolon")
    if not t:
        raise NftError("Error: syntax error, unexpected newline")
    return {"text": _show(t), "tests": tests, "verdict": verdict}


def _show(t):
    text = " ".join(t).replace(" ,", ",")
    return re.sub(r"\b((?:iif|oif)(?:name)?(?: !=)?) ([\w.@-]+)", r'\1 "\2"', text)


class Ruleset:
    def __init__(self):
        self.tables = {}

    def snapshot(self):
        copy = Ruleset()
        copy.tables = {k: {n: Chain(c.name, c.kind, c.hook, c.priority, c.policy, list(c.rules)) for n, c in v.items()}
                       for k, v in self.tables.items()}
        return copy

    def command(self, t, devices):
        if not t:
            raise NftError("Error: syntax error, unexpected newline")
        if t[:2] == ["flush", "ruleset"]:
            self.tables = {}
            return ""
        if t[:2] == ["list", "ruleset"]:
            return self.text()
        if t[0] in ("add", "create", "insert", "delete", "flush") and len(t) > 1:
            verb, what, rest = t[0], t[1], t[2:]
        elif t[0] == "table":
            verb, what, rest = "add", "table", t[1:]
        else:
            raise Unmodelled(f"nft {' '.join(t[:2])}")
        family = "ip"
        if rest and rest[0] in ("ip", "ip6", "inet", "arp", "bridge", "netdev"):
            family, rest = rest[0], rest[1:]
        if not rest:
            raise NftError("Error: syntax error, unexpected newline")
        key, rest = (family, rest[0]), rest[1:]
        if what == "table":
            if verb == "delete" and key not in self.tables:
                raise NftError("Error: Could not process rule: No such file or directory")
            if verb in ("delete", "flush"):
                if verb == "delete":
                    del self.tables[key]
                else:
                    for c in self.tables.get(key, {}).values():
                        c.rules = []
                return ""
            self.tables.setdefault(key, {})
            if rest and rest[0] == "{":
                self._table_body(key, rest, devices)
            return ""
        if what not in ("chain", "rule"):
            raise Unmodelled(f"nft {verb} {what}")
        table = self.tables.get(key)
        if table is None or not rest:
            raise NftError("Error: Could not process rule: No such file or directory")
        name, rest = rest[0], rest[1:]
        if what == "chain" and verb in ("add", "create"):
            self._chain(table, name, rest)
            return ""
        if name not in table:
            raise NftError("Error: Could not process rule: No such file or directory")
        if what == "chain":
            if verb == "flush":
                table[name].rules = []
            elif table[name].rules:
                raise NftError("Error: Could not process rule: Device or resource busy")
            else:
                del table[name]
            return ""
        if verb not in ("add", "insert") or rest[:1] in (["handle"], ["position"], ["index"]):
            raise Unmodelled(f"nft {verb} rule by handle")
        rule = parse_rule(rest, devices)
        table[name].rules.insert(0 if verb == "insert" else len(table[name].rules), rule)
        return ""

    def _chain(self, table, name, body):
        chain = table.get(name) or Chain(name)
        inner = [x for x in body if x not in "{}"]
        for part in " ".join(inner).split(";"):
            w = part.split()
            if not w:
                continue
            if w[0] == "type":
                if len(w) < 6 or w[2] != "hook" or w[3] not in HOOKS or w[4] != "priority":
                    raise NftError("Error: syntax error, unexpected string")
                try:
                    level = PRIORITY[w[5]] if w[5] in PRIORITY else int(w[5])
                except ValueError:
                    raise NftError("Error: syntax error, unexpected string") from None
                if chain.hook and (chain.kind, chain.hook, chain.priority) != (w[1], w[3], level):
                    raise NftError("Error: Could not process rule: File exists")
                chain.kind, chain.hook, chain.priority = w[1], w[3], level
            elif w[0] == "policy" and len(w) == 2 and w[1] in ("accept", "drop"):
                if not chain.hook:
                    raise NftError("Error: Could not process rule: Operation not supported")
                chain.policy = w[1]
            else:
                raise NftError("Error: syntax error, unexpected string")
        table[name] = chain

    def _table_body(self, key, t, devices):
        i = 1
        while i < len(t) and t[i] != "}":
            if t[i] == ";":
                i += 1
                continue
            if t[i] != "chain" or i + 2 >= len(t) or t[i + 2] != "{":
                raise Unmodelled(f"\"{t[i]}\" inside a table")
            name, i, depth, line, lines = t[i + 1], i + 3, 0, [], []
            while i < len(t) and (t[i] != "}" or depth):
                depth += (t[i] == "{") - (t[i] == "}")
                if t[i] == ";" and not depth:
                    lines.append(line)
                    line = []
                else:
                    line.append(t[i])
                i += 1
            if i >= len(t):
                raise NftError("Error: syntax error, unexpected end of file")
            lines.append(line)
            head = [x for x in lines if x and x[0] in ("type", "policy")]
            self._chain(self.tables[key], name, [w for x in head for w in [*x, ";"]])
            self.tables[key][name].rules += [parse_rule(x, devices) for x in lines if x and x[0] not in ("type", "policy")]
            i += 1
        if i >= len(t):
            raise NftError("Error: syntax error, unexpected end of file")

    def load(self, text, devices):
        """nft -f: the whole file or nothing."""
        trial = self.snapshot()
        # Inside a file a line end closes a statement, as a semicolon does.
        t = tokens("\n".join(line.split("#")[0].rstrip() + (" ;" if line.split("#")[0].strip() else "")
                             for line in text.splitlines()))
        i = 0
        while i < len(t):
            if t[i] == ";":
                i += 1
                continue
            start, depth = i, 0
            while i < len(t) and (t[i] != ";" or depth):
                depth += (t[i] == "{") - (t[i] == "}")
                i += 1
            part = t[start:i]
            for k in range(len(part) - 1, 0, -1):
                if part[k] == ";" and part[k - 1] in "{;":
                    del part[k]
            trial.command(part, devices)
        self.tables = trial.tables

    def text(self):
        out = []
        for (family, name), chains in self.tables.items():
            out.append(f"table {family} {name} {{")
            for c in chains.values():
                out.append(f"\tchain {c.name} {{")
                if c.hook:
                    label = next((k for k, v in PRIORITY.items() if v == c.priority and k in
                                  (("srcnat",) if c.hook == "postrouting" else ("dstnat", "filter", "raw", "mangle"))),
                                 c.priority)
                    out.append(f"\t\ttype {c.kind} hook {c.hook} priority {label}; policy {c.policy};")
                out += [f"\t\t{r['text']}" for r in c.rules] + ["\t}"]
            out.append("}")
        return "\n".join(out)

    def verdict(self, hook, packet, kind="filter"):
        """A drop in any chain is final. An accept only ends its own chain."""
        chains = [(c.priority, family, table, c) for (family, table), v in self.tables.items() if family in ("ip", "inet")
                  for c in v.values() if c.hook == hook and (c.kind == "nat") == (kind == "nat")]
        why, near = None, []
        for _, family, table, c in sorted(chains, key=lambda x: x[0]):
            decided = False
            for r in c.rules:
                missed = next((t for t in r["tests"] if not _hit(t, packet)), None)
                if missed:
                    near.append((r, missed))
                    continue
                if not r["verdict"]:
                    continue
                what, value = r["verdict"]
                if what in ("drop", "reject"):
                    return Verdict(False, f"chain {c.name} in table {table}: rule \"{r['text']}\"", near=near)
                if what in ("masquerade", "snat"):
                    return Verdict(True, f"rule \"{r['text']}\"", value or "masquerade", near)
                why, decided = f"rule \"{r['text']}\"", True
                break
            if not decided and c.policy == "drop":
                return Verdict(False, f"chain {c.name} in table {table}: no rule accepts it, and the policy is drop",
                               near=near, chain=(family, table, c.name))
        return Verdict(True, why, near=near)


def _hit(test, p):
    what, values, negate = test
    if what in ("in", "out"):
        hit = any(p.get(what) == v or (v.endswith("*") and str(p.get(what)).startswith(v[:-1])) for v in values)
    elif what in ("saddr", "daddr"):
        hit = any(ipaddress.ip_address(p[what]) in n for n in values if n.version == 4)
    elif what == "dport":
        hit = any(a <= p.get("dport", -1) <= b for a, b in values)
    else:
        hit = p.get(what) in values
    return hit != bool(negate)
