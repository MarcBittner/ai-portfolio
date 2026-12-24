"""The subset of Sigma this tool evaluates. Anything outside it is refused, never ignored."""

import fnmatch
import re
from functools import lru_cache

COMPARE = {"contains", "startswith", "endswith", "gte", "lte"}
MODIFIERS = COMPARE | {"all"}
TOKEN = re.compile(r"\s*(\(|\)|\d+(?=\s+of\b)|[A-Za-z0-9_*]+)")


class SigmaError(ValueError):
    pass


def check_selection(sel, where="selection"):
    for item in sel if isinstance(sel, list) else [sel]:
        if not isinstance(item, dict) or not item:
            raise SigmaError(f"{where}: must be a map of field: value (or a list of such maps)")
        for key, value in item.items():
            mods = str(key).split("|")[1:]
            unknown = [m for m in mods if m not in MODIFIERS]
            if unknown:
                raise SigmaError(f"{where}: modifier '{unknown[0]}' is not supported")
            if len(COMPARE & set(mods)) > 1:
                raise SigmaError(f"{where}: {key} may use only one of {', '.join(sorted(COMPARE))}")
            values = value if isinstance(value, list) else [value]
            if any(isinstance(v, (dict, list)) for v in values) or len(values) > 100:
                raise SigmaError(f"{where}: {key} needs a value or a short list of values")
            if {"gte", "lte"} & set(mods) and not all(_is_number(v) for v in values):
                raise SigmaError(f"{where}: {key} needs a number")
            if any(isinstance(v, str) and (len(v) > 200 or v.count("*") > 6) for v in values):
                raise SigmaError(f"{where}: {key} has a value that is too long or has too many wildcards")


def _is_number(v):
    try:
        return float(v) == float(v)
    except (TypeError, ValueError):
        return False


@lru_cache(maxsize=2000)
def _pattern(text):
    """(plain text, glob or None). In Sigma a backslash makes the next *, ? or backslash an ordinary sign."""
    plain, glob, wild, i = "", "", False, 0
    while i < len(text):
        sign = text[i]
        if sign == "\\" and text[i + 1:i + 2] in ("*", "?", "\\"):
            i += 1
            sign = text[i]
        elif sign in "*?":
            wild, glob, i = True, glob + sign, i + 1
            continue
        plain += sign
        glob += f"[{sign}]" if sign in "*?[" else sign
        i += 1
    return plain, glob if wild else None


def _text(v):
    return str(v).lower() if not isinstance(v, bool) else ("true" if v else "false")


def _one(actual, expected, mods):
    if actual is None:
        return expected is None
    if expected is None:
        return False
    if "gte" in mods or "lte" in mods:
        try:
            a, e = float(actual), float(expected)
        except (TypeError, ValueError):
            return False
        return a >= e if "gte" in mods else a <= e
    a, (e, glob) = _text(actual), _pattern(_text(expected))
    if glob is not None:
        before = "*" if {"contains", "endswith"} & set(mods) else ""
        after = "*" if {"contains", "startswith"} & set(mods) else ""
        return fnmatch.fnmatchcase(a, before + glob + after)
    if "contains" in mods:
        return e in a
    if "startswith" in mods:
        return a.startswith(e)
    if "endswith" in mods:
        return a.endswith(e)
    return a == e


def matches(sel, event):
    if isinstance(sel, list):
        return any(matches(item, event) for item in sel)
    for key, expected in sel.items():
        field, *mods = str(key).split("|")
        values = expected if isinstance(expected, list) else [expected]
        hits = (_one(event.get(field), v, mods) for v in values)
        if not (all(hits) if "all" in mods else any(hits)):
            return False
    return True


def fields(sel):
    return {str(k).split("|")[0] for item in (sel if isinstance(sel, list) else [sel]) for k in item}


def _and(a, b):
    return lambda t: a(t) and b(t)


def _or(a, b):
    return lambda t: a(t) or b(t)


def compile_condition(condition, names):
    """Return f(event_truths: dict) -> bool for 'a and not (b or 1 of sel*)'."""
    text = str(condition).strip()
    tokens, pos = [], 0
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise SigmaError(f"condition: cannot read '{text[pos:pos + 20]}'")
        tokens.append(m.group(1))
        pos = m.end()
    if not tokens or len(tokens) > 60:
        raise SigmaError("condition: empty or too long")

    def peek():
        return tokens[0] if tokens else None

    def atom():
        if not tokens:
            raise SigmaError("condition: ends too early")
        tok = tokens.pop(0)
        if tok == "not":
            inner = atom()
            return lambda t: not inner(t)
        if tok == "(":
            inner = either()
            if not tokens or tokens.pop(0) != ")":
                raise SigmaError("condition: missing ')'")
            return inner
        if (tok.isdigit() or tok == "all") and peek() == "of":
            tokens.pop(0)
            pattern = tokens.pop(0) if tokens else ""
            group = [n for n in names if pattern == "them" or fnmatch.fnmatchcase(n, pattern)]
            if not group:
                raise SigmaError(f"condition: no selection matches '{pattern}'")
            need = len(group) if tok == "all" else int(tok)
            return lambda t: sum(t[n] for n in group) >= need
        if tok not in names:
            raise SigmaError(f"condition: '{tok}' is not a selection in this rule")
        return lambda t: t[tok]

    def both():
        left = atom()
        while peek() == "and":
            tokens.pop(0)
            left = _and(left, atom())
        return left

    def either():
        left = both()
        while peek() == "or":
            tokens.pop(0)
            left = _or(left, both())
        return left

    try:
        result = either()
    except RecursionError:
        raise SigmaError("condition: nested too deeply") from None
    if tokens:
        raise SigmaError(f"condition: unexpected '{tokens[0]}'")
    return result
