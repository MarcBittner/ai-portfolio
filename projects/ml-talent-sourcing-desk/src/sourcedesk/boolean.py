"""Recruiter-style boolean: AND, OR, NOT, -term, "quoted phrases", parentheses; a space means AND."""
import re

TOKEN = re.compile(r'\s*(\(|\)|-?"[^"]*"|[^\s()"]+)')


class BadQuery(ValueError):
    pass


def tokens(q: str) -> list[str]:
    out, pos = [], 0
    q = q.strip()
    while pos < len(q):
        m = TOKEN.match(q, pos)
        if not m:
            raise BadQuery("Unclosed quotation mark")
        tok, pos = m.group(1), m.end()
        if tok.startswith("-") and len(tok) > 1:
            out += ["NOT", tok[1:]]
        else:
            out.append(tok)
    return out


def compile_query(q: str):
    """Return a function text -> bool."""
    toks = tokens(q)
    if not toks:
        raise BadQuery("The search is empty")
    if len(toks) > 80:
        raise BadQuery("The search is longer than 80 terms")
    i = 0

    def peek():
        return toks[i] if i < len(toks) else None

    def take():
        nonlocal i
        i += 1
        return toks[i - 1]

    def either():
        parts = [both()]
        while peek() == "OR":
            take()
            parts.append(both())
        return lambda t: any(p(t) for p in parts)

    def both():
        parts = [unary()]
        while peek() not in (None, ")", "OR"):
            if peek() == "AND":
                take()
            parts.append(unary())
        return lambda t: all(p(t) for p in parts)

    def unary():
        tok = peek()
        if tok in (None, ")", "AND", "OR"):
            raise BadQuery(f"A term is missing before {tok or 'the end'}")
        take()
        if tok == "NOT":
            inner = unary()
            return lambda t: not inner(t)
        if tok == "(":
            inner = either()
            if peek() != ")":
                raise BadQuery("A bracket is not closed")
            take()
            return inner
        return term(tok.strip('"'))

    fn = either()
    if peek() is not None:
        raise BadQuery("There is a closing bracket without an opening one")
    return fn


def term(word: str):
    pattern = re.compile(r"(?<![a-z0-9])" + re.escape(word.lower()) + r"(?![a-z0-9])")
    return lambda text: bool(pattern.search(text.lower()))
