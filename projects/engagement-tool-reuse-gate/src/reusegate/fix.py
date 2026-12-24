"""Replace what leads back to the client, and try the result on another client."""

import re

from .market import BROADER, ENOUGH, SECTORS, Company, clues
from .scan import INPUT, INPUTS_HEAD, Finding, scan
from .sheet import Client

SWAPS = ("name", "number", "derived", "source")


def declare(text: str, inputs: dict[str, str]) -> str:
    head = INPUTS_HEAD.search(text)
    listed = {m[1] for m in INPUT.finditer(text[head.end():])} if head else set()
    lines = "".join(f"- {{{{{name}}}}}: {about}\n" for name, about in inputs.items() if name not in listed)
    if not lines:
        return text
    if head:
        return text.rstrip("\n") + "\n" + lines
    return text.rstrip("\n") + "\n\n## Inputs\n" + lines


def apply_fixes(text: str, client: Client, market: list[Company], keys: list[str] | None) -> str:
    """Replace these findings by inputs; without keys, every name and figure that is surely the client's."""
    found = scan(text, client, market).findings
    if keys is None:
        chosen = [f for f in found if f.kind in ("name", "number", "derived") and f.sure]
    else:
        chosen = [f for f in found if f.key in keys]
    return _swap(text, chosen)


def _swap(text: str, chosen: list[Finding]) -> str:
    inputs: dict[str, str] = {}
    for f in chosen:
        if f.kind in SWAPS:
            inputs[f.becomes] = f.about
        elif f.kind == "undeclared":
            inputs[INPUT.fullmatch(f.text)[1]] = "ask the team to fill this in"
    last = len(text)
    for f in sorted(chosen, key=lambda f: -f.start):
        if f.end > last:
            continue
        if f.kind in SWAPS:
            text = f"{text[:f.start]}{{{{{f.becomes}}}}}{text[f.end:]}"
            last = f.start
        elif f.kind == "unused":
            line = text.rfind("\n", 0, f.start) + 1
            end = text.find("\n", f.start)
            text = text[:line] + (text[end + 1:] if end >= 0 else "")
            last = line
    return declare(text, inputs)


def widen(text: str, client: Client, market: list[Company], enough: int = ENOUGH) -> str:
    """Give up the fewest clues until enough companies fit the description."""
    change = scan(text, client, market, enough=enough).change
    blank = INPUT.sub(lambda m: "\x00" * len(m[0]), text)
    for c in sorted(clues(blank), key=lambda c: -c.start):
        if c.what not in change:
            continue
        before, after = text[:c.start], text[c.start + len(c.text):]
        if c.what == "sector" and c.value in SECTORS:
            put = BROADER[SECTORS[c.value][0]][0] + ("s" if c.text.lower().endswith("s") else "")
        elif c.what == "region":
            put = "United States" if re.search(r"\bthe $", before) else "the United States"
        else:
            put = ""
            if c.what == "size":
                before = re.sub(r",? *\b(?:with|of|has|and) +$", "", before)
            elif c.what == "sector":
                put = "company"
            if not put and before.endswith((" ", "\n")) or not before:
                after = after.lstrip(" ")
        text = before + put + after
    return _articles(text)


def _articles(text: str) -> str:
    return re.sub(r"\b([Aa])n? (?=(family|private|listed|specialty|consumer|distributor|financial|pet|garden|outdoor|"
                  r"industrial|craft|snack|credit|community|company|member)\b)",
                  lambda m: f"{m[1]}{'n' if m[2][0] in 'aeiou' else ''} ", text)


def fill(text: str, values: dict[str, str], client: Client, market: list[Company]) -> dict:
    """The text the next team would run, what it still asks for, and what of the first client is in it."""
    head = INPUTS_HEAD.search(text)
    body = text[:head.start()].rstrip() if head else text
    missing: list[str] = []

    def put(m):
        value = values.get(m[1], "")
        if not value and m[1] not in missing:
            missing.append(m[1])
        return value or m[0]

    # Look before the new values go in: a figure of the next client may match one of the first by chance.
    seen = scan(body, client, market)
    leaks = [f.text for f in seen.findings if f.kind in SWAPS and f.sure]
    few = seen.fits if any(f.kind == "profile" for f in seen.findings) else None
    return {"text": INPUT.sub(put, body), "missing": missing, "leaks": leaks, "few": few}
