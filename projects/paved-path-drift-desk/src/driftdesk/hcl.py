"""Reader for the Terraform subset the scanner needs: blocks, attributes, lists, maps and jsonencode()."""
import re

TOKEN = re.compile(r'(?P<skip>\s+|\#[^\n]*|//[^\n]*|/\*.*?\*/)|(?P<str>"(?:\\.|[^"\\\n])*")|(?P<punct>[{}\[\]=,:()])|(?P<word>[A-Za-z0-9_.\-*$/]+)', re.S)


class ParseError(ValueError):
    pass


def _tokens(text):
    pos, out = 0, []
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise ParseError(f"cannot read line {text.count(chr(10), 0, pos) + 1}")
        if m.lastgroup != "skip":
            out.append((m.lastgroup, m.group(), pos, m.end()))
        pos = m.end()
    return out


class _Reader:
    def __init__(self, text):
        self.t, self.i = _tokens(text), 0

    def peek(self, ahead=0):
        return self.t[self.i + ahead][1] if self.i + ahead < len(self.t) else None

    def take(self, want=None):
        if self.i >= len(self.t):
            raise ParseError("file ends inside a block")
        tok = self.t[self.i]
        if want and tok[1] != want:
            raise ParseError(f"expected {want!r}, found {tok[1]!r}")
        self.i += 1
        return tok

    def value(self, depth):
        if depth > 20:
            raise ParseError("nesting too deep")
        kind, tok, _, _ = self.take()
        if kind == "str":
            return tok[1:-1].replace('\\"', '"')
        if tok == "[":
            out = []
            while self.peek() != "]":
                out.append(self.value(depth + 1))
                if self.peek() == ",":
                    self.take()
            self.take("]")
            return out
        if tok == "{":
            out = {}
            while self.peek() != "}":
                key = self.take()[1].strip('"')
                self.take(":" if self.peek() == ":" else "=")
                out[key] = self.value(depth + 1)
                if self.peek() == ",":
                    self.take()
            self.take("}")
            return out
        if kind != "word":
            raise ParseError(f"unexpected {tok!r}")
        if self.peek() == "(":
            self.take()
            args = []
            while self.peek() != ")":
                args.append(self.value(depth + 1))
                if self.peek() == ",":
                    self.take()
            self.take(")")
            return args[0] if tok == "jsonencode" and args else f"{tok}(...)"
        return {"true": True, "false": False}.get(tok, tok)

    def body(self, depth):
        out = {}
        while self.peek() not in (None, "}"):
            name = self.take()[1]
            if self.peek() == "=":
                self.take()
                out[name] = self.value(depth + 1)
                continue
            while self.peek() != "{":
                self.take()
            self.take("{")
            out.setdefault(name, []).append(self.body(depth + 1))
            self.take("}")
        return out


def parse(text):
    """Top-level blocks as units: id, type, body and the character span they occupy."""
    r, units = _Reader(text), []
    while r.peek() is not None:
        _, kind, start, _ = r.take()
        labels = []
        while r.peek() != "{":
            labels.append(r.take()[1].strip('"'))
        r.take("{")
        body = r.body(1)
        end = r.take("}")[3]
        uid = ".".join(labels) if kind == "resource" else ".".join([kind, *labels])
        units.append({"id": uid, "type": labels[0] if kind == "resource" and labels else kind,
                      "body": body, "start": start, "end": end})
    return units
