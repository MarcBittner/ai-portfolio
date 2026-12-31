"""A parser for the part of the Terraform language this configuration uses, and a plan made by comparing two parsed texts."""

import re

TOKEN = re.compile(r'(?P<ws>\s+|#[^\n]*|//[^\n]*)|(?P<str>"(?:\\.|[^"\\])*")|(?P<num>\d+(?:\.\d+)?)|(?P<name>[A-Za-z_][\w\-.]*)|(?P<sym>[{}\[\]=,:])')


class HclError(ValueError):
    pass


def tokens(text):
    out, pos, line = [], 0, 1
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise HclError(f"line {line}: cannot read {text[pos:pos + 20]!r}")
        if m.lastgroup != "ws":
            out.append((m.lastgroup, m.group(), line))
        line += m.group().count("\n")
        pos = m.end()
    return out


class Parser:
    def __init__(self, text):
        self.t, self.i = tokens(text), 0

    def peek(self, ahead=0):
        return self.t[self.i + ahead] if self.i + ahead < len(self.t) else ("end", "", 0)

    def take(self, sym=None):
        tok = self.peek()
        if tok[0] == "end" or (sym and tok[1] != sym):
            raise HclError(f"line {tok[2]}: expected {sym or 'more text'}, found {tok[1] or 'the end'!r}")
        self.i += 1
        return tok

    def value(self):
        kind, text, line = self.take()
        if kind == "str":
            return text[1:-1]
        if kind == "num":
            return float(text) if "." in text else int(text)
        if kind == "name":
            return {"true": True, "false": False, "null": None}.get(text, {"ref": text})
        if text == "[":
            items = []
            while self.peek()[1] != "]":
                items.append(self.value())
                if self.peek()[1] == ",":
                    self.take()
            self.take("]")
            return items
        if text == "{":
            obj = {}
            while self.peek()[1] != "}":
                key = self.take()[1].strip('"')
                self.take(":" if self.peek()[1] == ":" else "=")
                obj[key] = self.value()
                if self.peek()[1] == ",":
                    self.take()
            self.take("}")
            return obj
        raise HclError(f"line {line}: no value starts with {text!r}")

    def body(self):
        out = {}
        while self.peek()[1] not in ("}", ""):
            kind, name, line = self.take()
            if kind != "name":
                raise HclError(f"line {line}: expected a name, found {name!r}")
            if self.peek()[1] == "=":
                self.take()
                if name in out:
                    raise HclError(f"line {line}: {name} is set twice")
                out[name] = self.value()
                continue
            while self.peek()[0] == "str":
                self.take()
            self.take("{")
            out.setdefault(name, []).append(self.body())
            self.take("}")
        return out


def parse(text):
    """Address -> attributes, for resource, data and module blocks."""
    p, out = Parser(text), {}
    while p.peek()[0] != "end":
        kind = p.take()[1]
        labels = []
        while p.peek()[0] == "str":
            labels.append(p.take()[1][1:-1])
        want = {"resource": 2, "data": 2, "module": 1}.get(kind)
        if want != len(labels):
            raise HclError(f"unsupported block: {kind} with {len(labels)} labels")
        address = ".".join(labels if kind == "resource" else [kind, *labels])
        if address in out:
            raise HclError(f"{address} is declared twice")
        p.take("{")
        out[address] = p.body()
        p.take("}")
    return out


def references(value):
    if isinstance(value, dict):
        if set(value) == {"ref"}:
            yield value["ref"]
        else:
            for v in value.values():
                yield from references(v)
    elif isinstance(value, list):
        for v in value:
            yield from references(v)
    elif isinstance(value, str):
        yield from re.findall(r"\$\{([\w.\-]+)\}", value)


def unresolved(config):
    missing = []
    for ref in references(list(config.values())):
        parts = ref.split(".")
        address = ".".join(parts[: 3 if parts[0] == "data" else 2])
        if address not in config:
            missing.append(ref)
    return sorted(set(missing))


def plan(before, after):
    changes = []
    for address in sorted(set(before) | set(after)):
        old, new = before.get(address), after.get(address)
        if old == new:
            continue
        action = "create" if old is None else "delete" if new is None else "update"
        keys = sorted(k for k in set(old or {}) | set(new or {}) if (old or {}).get(k) != (new or {}).get(k))
        changes.append({"address": address, "action": action, "attributes": [{"name": k, "before": (old or {}).get(k), "after": (new or {}).get(k)} for k in keys]})
    return changes
