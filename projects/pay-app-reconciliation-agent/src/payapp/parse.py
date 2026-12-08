"""Deterministic parser for the pay-application text. Anything it cannot read is an error, never a guess."""

import re

from .data import cents


class ParseError(ValueError):
    pass


def _cols(line: str, n: int) -> list[str]:
    parts = [p.strip() for p in line.split("|")]
    if len(parts) != n:
        raise ParseError(f"expected {n} columns, got {len(parts)}: {line[:60]}")
    return parts


def _money(s: str) -> int:
    if not re.fullmatch(r"[($-]*[\d,]+(\.\d{1,2})?\)?", s.strip()):
        raise ParseError(f"not an amount: {s!r}")
    return cents(s)


def parse(text: str) -> dict:
    if len(text) > 20000:
        raise ParseError("document too large")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    app: dict = {"lines": [], "cos": [], "claimed": {}, "waiver": None}
    section = ""
    for ln in lines:
        head = re.match(r"PAY APPLICATION\s+(\d+)$", ln)
        if head:
            app["no"] = int(head.group(1))
            continue
        m = re.match(r"Contract:\s*(\S+)\s*\|\s*Period to:\s*(\d{4}-\d{2}-\d{2})\s*\|\s*Retainage:\s*(\d+)%$", ln)
        if m:
            app["contract"], app["period"], app["retainage_pct"] = m[1], m[2], int(m[3])
            continue
        if ln in ("LINES", "CHANGE ORDERS", "TOTALS", "LIEN WAIVER"):
            section = ln
            continue
        if section == "LINES":
            if ln.startswith("no |"):
                continue
            c = _cols(ln, 8)
            app["lines"].append({"no": int(c[0]), "desc": c[1], "scheduled": _money(c[2]),
                                 "prev": _money(c[3]), "this": _money(c[4]), "stored": _money(c[5]),
                                 "completed": _money(c[6]), "balance": _money(c[7])})
        elif section == "CHANGE ORDERS":
            if ln.startswith("id |"):
                continue
            c = _cols(ln, 5)
            app["cos"].append({"id": c[0], "desc": c[1], "amount": _money(c[2]),
                               "prev": _money(c[3]), "this": _money(c[4])})
        elif section == "TOTALS":
            k, _, v = ln.partition(":")
            key = {"Total completed and stored": "completed", "Retainage": "retainage",
                   "Earned less retainage": "earned", "Previous certificates": "prev_cert",
                   "Current payment due": "due"}.get(k.strip())
            if not key:
                raise ParseError(f"unknown totals row: {k[:40]}")
            app["claimed"][key] = _money(v)
        elif section == "LIEN WAIVER":
            c = _cols(ln, 4)
            thr = re.fullmatch(r"through (\d{4}-\d{2}-\d{2})", c[1])
            amt = re.fullmatch(r"amount (.+)", c[2])
            sig = re.fullmatch(r"signed: (yes|no)", c[3])
            if not (thr and amt and sig):
                raise ParseError("unreadable lien waiver row")
            app["waiver"] = {"kind": c[0], "through": thr[1], "amount": _money(amt[1]),
                             "signed": sig[1] == "yes"}
    for need in ("no", "contract", "period", "retainage_pct"):
        if need not in app:
            raise ParseError(f"missing header field: {need}")
    if not app["lines"]:
        raise ParseError("no SOV lines found")
    if set(app["claimed"]) != {"completed", "retainage", "earned", "prev_cert", "due"}:
        raise ParseError("totals block incomplete")
    if app["waiver"] is None:
        raise ParseError("no lien waiver row")
    return app
