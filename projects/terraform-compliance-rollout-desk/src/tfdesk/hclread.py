"""A small HCL reader for the subset of Terraform used in infra/.

Reads the real .tf files at runtime so the drift and compliance checks run on
the reviewed configuration itself, not on a copy of it.
"""

from __future__ import annotations

from pathlib import Path


class HclError(ValueError):
    pass


def _tokenize(src: str) -> list[tuple[str, object]]:
    toks: list[tuple[str, object]] = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c in " \t\r\n":
            i += 1
        elif c == "#" or src.startswith("//", i):
            j = src.find("\n", i)
            i = n if j < 0 else j + 1
        elif src.startswith("/*", i):
            j = src.find("*/", i + 2)
            if j < 0:
                raise HclError("unterminated block comment")
            i = j + 2
        elif src.startswith("<<", i):
            j = src.find("\n", i)
            if j < 0:
                raise HclError("heredoc with no body")
            header = src[i + 2:j].strip()
            dedent = header.startswith("-")
            name = header[1:] if dedent else header
            body_start = j + 1
            lines: list[str] = []
            k = body_start
            while k <= n:
                e = src.find("\n", k)
                line = src[k:] if e < 0 else src[k:e]
                if line.strip() == name:
                    k = n if e < 0 else e + 1
                    break
                lines.append(line)
                if e < 0:
                    raise HclError(f"unterminated heredoc {name}")
                k = e + 1
            if dedent:
                indents = [len(ln) - len(ln.lstrip()) for ln in lines if ln.strip()]
                cut = min(indents) if indents else 0
                lines = [ln[cut:] for ln in lines]
            toks.append(("STRING", "\n".join(lines)))
            i = k
        elif c == '"':
            i += 1
            out: list[str] = []
            while i < n and src[i] != '"':
                if src[i] == "\\" and i + 1 < n:
                    esc = src[i + 1]
                    out.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(esc, "\\" + esc))
                    i += 2
                else:
                    out.append(src[i])
                    i += 1
            if i >= n:
                raise HclError("unterminated string")
            i += 1
            toks.append(("STRING", "".join(out)))
        elif c in "{}[]()=,":
            toks.append((c, c))
            i += 1
        elif c in "+-*/":
            toks.append(("OP", c))
            i += 1
        elif c.isdigit() or (c == "-" and i + 1 < n and src[i + 1].isdigit()):
            j = i + 1
            while j < n and (src[j].isdigit() or src[j] == "."):
                j += 1
            raw = src[i:j]
            toks.append(("NUMBER", float(raw) if "." in raw else int(raw)))
            i = j
        else:
            j = i
            while j < n and (src[j].isalnum() or src[j] in "_-.:$"):
                j += 1
            if j == i:
                raise HclError(f"unexpected character {c!r} at {i}")
            toks.append(("IDENT", src[i:j]))
            i = j
    return toks


class _P:
    def __init__(self, toks: list[tuple[str, object]]):
        self.t = toks
        self.i = 0

    def peek(self, off: int = 0) -> tuple[str, object] | None:
        j = self.i + off
        return self.t[j] if j < len(self.t) else None

    def take(self, kind: str | None = None):
        tok = self.peek()
        if tok is None:
            raise HclError("unexpected end of file")
        if kind and tok[0] != kind:
            raise HclError(f"expected {kind}, got {tok[0]} ({tok[1]!r})")
        self.i += 1
        return tok

    def expr(self):
        left = self._primary()
        while self.peek() and self.peek()[0] == "OP":
            op = str(self.take()[1])
            right = self._primary()
            numeric = isinstance(left, (int, float)) and isinstance(right, (int, float))
            left = {"+": left + right, "-": left - right, "*": left * right, "/": left / right}[op] if numeric else f"({left} {op} {right})"
        return left

    def _primary(self):
        tok = self.peek()
        if tok is None:
            raise HclError("expected a value")
        kind, val = tok
        if kind == "STRING":
            self.i += 1
            return val
        if kind == "NUMBER":
            self.i += 1
            return val
        if kind == "IDENT":
            self.i += 1
            word = str(val)
            if word in ("true", "false"):
                return word == "true"
            if word == "null":
                return None
            if self.peek() and self.peek()[0] == "(":
                self.take("(")
                args = []
                while self.peek() and self.peek()[0] != ")":
                    args.append(self.expr())
                    if self.peek() and self.peek()[0] == ",":
                        self.i += 1
                self.take(")")
                return "${" + word + "(" + ",".join(str(a) for a in args) + ")}"
            return "${" + word + "}"
        if kind == "[":
            self.i += 1
            items = []
            while self.peek() and self.peek()[0] != "]":
                items.append(self.expr())
                if self.peek() and self.peek()[0] == ",":
                    self.i += 1
            self.take("]")
            return items
        if kind == "{":
            self.i += 1
            obj = {}
            while self.peek() and self.peek()[0] != "}":
                k = self.take()
                if k[0] not in ("IDENT", "STRING"):
                    raise HclError(f"bad object key {k!r}")
                self.take("=")
                obj[str(k[1])] = self.expr()
                if self.peek() and self.peek()[0] == ",":
                    self.i += 1
            self.take("}")
            return obj
        raise HclError(f"unexpected token {tok!r}")

    def body(self) -> dict:
        out: dict = {}
        while self.peek() and self.peek()[0] != "}":
            tok = self.take()
            if tok[0] != "IDENT":
                raise HclError(f"expected attribute or block, got {tok!r}")
            name = str(tok[1])
            nxt = self.peek()
            if nxt and nxt[0] == "=":
                self.i += 1
                out[name] = self.expr()
                continue
            labels = []
            while self.peek() and self.peek()[0] in ("STRING", "IDENT"):
                labels.append(str(self.take()[1]))
            self.take("{")
            inner = self.body()
            self.take("}")
            block = {"labels": labels, "body": inner}
            out.setdefault("__blocks__", {}).setdefault(name, []).append(block)
        return out


def parse(src: str) -> dict:
    p = _P(_tokenize(src))
    body = p.body()
    if p.peek() is not None:
        raise HclError("trailing tokens")
    return body.get("__blocks__", {})


def _attrs(body: dict) -> dict:
    out = {}
    blocks = body.get("__blocks__", {})
    for k, v in body.items():
        if k != "__blocks__":
            out[k] = v
    for k, blist in blocks.items():
        out[k] = [_attrs(b["body"]) for b in blist]
    return out


def load_infra(infra_root: Path) -> dict:
    """Parse root + module files into modules, resources and variables."""
    modules: dict[str, dict] = {"": {"inputs": {}, "resources": [], "variables": {}, "source": "infra/main.tf"}}
    for tf in sorted(infra_root.glob("*.tf")):
        doc = parse(tf.read_text())
        for blk in doc.get("module", []):
            name = blk["labels"][0]
            modules[""][ "inputs"][name] = _attrs(blk["body"])
        for blk in doc.get("variable", []):
            modules[""]["variables"][blk["labels"][0]] = _attrs(blk["body"])
    for mdir in sorted((infra_root / "modules").iterdir()):
        if not mdir.is_dir():
            continue
        mod = {"inputs": dict(modules[""]["inputs"].get(mdir.name, {})), "resources": [], "variables": {}, "source": f"infra/modules/{mdir.name}"}
        for tf in sorted(mdir.glob("*.tf")):
            doc = parse(tf.read_text())
            for blk in doc.get("variable", []):
                mod["variables"][blk["labels"][0]] = _attrs(blk["body"])
            for blk in doc.get("resource", []):
                rtype, rname = blk["labels"][0], blk["labels"][1]
                mod["resources"].append({
                    "type": rtype, "name": rname,
                    "file": f"infra/modules/{mdir.name}/{tf.name}",
                    "attrs": _attrs(blk["body"]),
                })
        modules[mdir.name] = mod
    return modules
