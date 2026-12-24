"""Reads one raw extract and checks it against its manifest before anything else may use it."""

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from .models import Manifest

FIRST_DAY, LAST_DAY = "2026-06-29", "2026-08-23"
FISCAL_PERIODS = {(26, 7): "P7", (26, 8): "P8"}
MAX_LINES = 5000

IBMI_HEAD = ["ITEM NUMBER", "SHIP-TO", "SHIPPED", "ORDER", "QTY-CS", "EXT-AMT"]
SAP_HEAD = ["VBELN", "POSNR", "VBTYP", "FKDAT", "KUNAG", "MATNR", "FKIMG", "VRKME", "NETWR", "WAERK"]
JDE_HEAD = ["FY", "PN", "SRP1", "AN8", "SOQS", "AEXP"]
MIX_HEAD = ["LITM", "AN8", "SOQS", "AEXP"]

# Billing document category: credit memos and cancellations are printed without a sign.
VBTYP_SIGN = {"M": 1, "P": 1, "S": 1, "N": -1, "O": -1}

NAMES = {
    "ibmi": "North, IBM i",
    "sap": "Canada, SAP",
    "jde": "West, JD Edwards",
    "jde_mix": "West, JD Edwards item history",
}


@dataclass
class Line:
    line_no: int
    raw: str
    doc: str
    item: str
    customer: str
    qty: int
    amount: int
    unit: str = "EA"
    currency: str = "USD"
    day: str | None = None
    fiscal: str | None = None
    family_code: str | None = None


@dataclass
class Landed:
    source: str
    checks: list[dict]
    lines: list[Line] = field(default_factory=list)
    manifest: Manifest | None = None
    sha256: str = ""

    @property
    def ok(self) -> bool:
        return all(c["state"] != "fail" for c in self.checks)


class BadLine(ValueError):
    pass


def _minor(text: str) -> int:
    m = re.fullmatch(r"(-?)(\d{1,10})\.(\d{2})", text)
    if not m:
        raise BadLine(f"'{text[:20]}' is not an amount")
    return (-1 if m[1] else 1) * (int(m[2]) * 100 + int(m[3]))


def _whole(text: str) -> int:
    if not re.fullmatch(r"-?\d{1,12}", text, re.ASCII):
        raise BadLine(f"'{text[:20]}' is not a whole number")
    return int(text)


def _day(text: str) -> str:
    try:
        if not re.fullmatch(r"\d{8}", text, re.ASCII):
            raise ValueError
        return date(int(text[:4]), int(text[4:6]), int(text[6:])).isoformat()
    except ValueError:
        raise BadLine(f"'{text[:20]}' is not a date") from None


def _ibmi_line(no: int, raw: str) -> Line | None:
    if not raw.strip() or raw.startswith((" SLS420R", " ITEM NUMBER", " *** FINAL TOTAL")):
        return None
    parts = raw.split()
    if len(parts) != 6:
        raise BadLine(f"expected 6 fields, found {len(parts)}")
    item, ship, cymd, order, qty, amt = parts

    def signed(t: str) -> str:
        return "-" + t[:-1] if t.endswith("-") else t

    if not re.fullmatch(r"[01]\d{6}", cymd, re.ASCII):
        raise BadLine(f"'{cymd[:20]}' is not a CYYMMDD date")
    day = _day(f"{19 + int(cymd[0])}{cymd[1:]}")
    return Line(
        no,
        raw,
        f"{order}/{item}",
        item,
        ship,
        _whole(signed(qty)),
        _minor(signed(amt).replace(",", "")),
        unit="CS",
        day=day,
    )


def _sap_line(no: int, raw: str) -> Line:
    f = _fields(raw, "|", len(SAP_HEAD))
    if f[2] not in VBTYP_SIGN:
        raise BadLine(f"billing type '{f[2][:5]}' is not one of M, N, O, P, S")
    q = re.fullmatch(r"(\d{1,10})\.000", f[6], re.ASCII)
    if not q:
        raise BadLine(f"'{f[6][:20]}' is not a whole quantity")
    sign = VBTYP_SIGN[f[2]]
    return Line(
        no,
        raw,
        f"{f[0]}/{f[1]}",
        f[5],
        f[4],
        sign * int(q[1]),
        sign * _minor(f[8]),
        unit=f[7],
        currency=f[9],
        day=_day(f[3]),
    )


def _jde_line(no: int, raw: str) -> Line:
    f = _fields(raw, ",", len(JDE_HEAD))
    period = FISCAL_PERIODS.get((_whole(f[0]), _whole(f[1])))
    if not period:
        raise BadLine(f"fiscal period {f[0][:5]}/{f[1][:5]} is outside P7 and P8 of 2026")
    return Line(no, raw, f"line {no}", "", f[3], _whole(f[4]), _whole(f[5]), fiscal=period, family_code=f[2])


def _mix_line(no: int, raw: str) -> Line:
    f = _fields(raw, ",", len(MIX_HEAD))
    return Line(no, raw, f"{f[0]}/{f[1]}", f[0], f[1], _whole(f[2]), _whole(f[3]))


def _fields(raw: str, sep: str, n: int) -> list[str]:
    f = [x.strip() for x in raw.split(sep)]
    if len(f) != n or not all(f):
        raise BadLine(f"expected {n} filled fields, found {sum(1 for x in f if x)}")
    if any(len(x) > 40 for x in f):
        raise BadLine("a field is longer than 40 characters")
    return f


READERS: dict[str, tuple[list[str], str | None, Callable[[int, str], Line | None]]] = {
    "ibmi": (IBMI_HEAD, None, _ibmi_line),
    "sap": (SAP_HEAD, "|", _sap_line),
    "jde": (JDE_HEAD, ",", _jde_line),
    "jde_mix": (MIX_HEAD, ",", _mix_line),
}


def _heading(source: str, lines: list[str]) -> tuple[bool, str]:
    want, sep, _ = READERS[source]
    if not any(x.strip() for x in lines):
        return False, "The file is empty."
    if sep is None:
        heads = [x for x in lines if x.lstrip().startswith("ITEM NUMBER")]
        if not heads:
            return False, "The heading line of the report is missing."
        found = re.split(r"\s{2,}", heads[0].strip())
    else:
        found = [x.strip() for x in lines[0].split(sep)]
    if found == want:
        return True, f"{len(want)} columns, in the agreed order."
    new = [x[:30] for x in found if x not in want][:4]
    gone = [x for x in want if x not in found]
    if not new and not gone:
        return False, "The columns are the agreed ones but in another order."
    return False, f"Not agreed: {', '.join(new) or 'none'}. Missing: {', '.join(gone) or 'none'}."


def _read(source: str, text: str) -> tuple[list[Line], list[str]]:
    raw = text.splitlines()
    start = 0 if source == "ibmi" else 1
    out, bad = [], []
    for no, line in enumerate(raw[start:], start + 1):
        if not line.strip():
            continue
        try:
            got = READERS[source][2](no, line)
            if got:
                out.append(got)
        except BadLine as e:
            bad.append(f"line {no}: {e}")
    return out, bad


def _codes(source: str, lines: list[Line], masters: dict) -> list[str]:
    """Things no reviewer can decide in the queue: they mean the file or a master table is wrong."""
    bad = []
    rates = {f["currency"] for f in masters["fx"]}
    families = {f["code"] for f in masters["families"]}
    known = {i["item"] for i in masters["item_master"] if i["source"] == "jde"}
    for x in lines:
        if x.day and not FIRST_DAY <= x.day <= LAST_DAY:
            bad.append(f"line {x.line_no}: {x.day} is outside {FIRST_DAY} to {LAST_DAY}")
        elif x.currency not in rates:
            bad.append(f"line {x.line_no}: no planning rate for {x.currency}")
        elif source == "jde" and x.family_code not in families:
            bad.append(f"line {x.line_no}: product code {x.family_code} has no family")
        elif source == "jde_mix" and x.item not in known:
            bad.append(f"line {x.line_no}: item {x.item} is not in the item master")
    if len({x.currency for x in lines}) > 1:
        bad.append("one file must hold one currency, or its control total means nothing")
    return bad


def money(minor: int) -> str:
    return f"{'-' if minor < 0 else ''}{abs(minor) // 100:,}.{abs(minor) % 100:02d}"


def land(source: str, text: str, manifest: Manifest, masters: dict) -> Landed:
    sha = hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()
    out = Landed(source, [], manifest=manifest, sha256=sha)

    def check(name: str, ok: bool, detail: str) -> bool:
        out.checks.append({"name": name, "state": "ok" if ok else "fail", "detail": detail})
        return ok

    if manifest.sha256:
        same = sha == manifest.sha256
        check("Checksum", same, f"SHA-256 {sha[:12]}" + ("" if same else f", the manifest says {manifest.sha256[:12]}"))
    else:
        out.checks.append({"name": "Checksum", "state": "skip", "detail": "The manifest has none."})
    ok, detail = _heading(source, text.splitlines())
    if not check("Columns", ok, detail):
        return out
    if len(text.splitlines()) > MAX_LINES:
        check("Lines", False, f"More than {MAX_LINES:,} lines. This demo stops there.")
        return out
    lines, bad = _read(source, text)
    if not check("Lines", not bad, _few(bad) if bad else "All lines can be read."):
        return out
    seen: set[str] = set()
    twice = [x.doc for x in lines if x.doc in seen or seen.add(x.doc)]
    check("Repeats", not twice, f"Sent twice: {', '.join(twice[:3])}" if twice else "No document line appears twice.")
    qty, amount = sum(x.qty for x in lines), sum(x.amount for x in lines)
    check("Rows", len(lines) == manifest.rows, f"{len(lines):,} read, manifest {manifest.rows:,}")
    check("Quantity", qty == manifest.qty, f"{qty:,} read, manifest {manifest.qty:,}")
    check("Amount", amount == manifest.amount, f"{money(amount)} read, manifest {money(manifest.amount)}")
    codes = _codes(source, lines, masters)
    check("Codes", not codes, _few(codes) if codes else "Dates, currency and product codes are known.")
    out.lines = lines
    return out


def _few(items: list[str]) -> str:
    more = f" And {len(items) - 3} more." if len(items) > 3 else ""
    return "; ".join(items[:3]) + "." + more


def make_manifest(source: str, text: str, masters: dict) -> Manifest:
    """What the sending system would write for this text. Lines that cannot be read are not counted."""
    lines, _ = _read(source, text) if text.strip() else ([], [])
    return Manifest(
        rows=len(lines),
        qty=sum(x.qty for x in lines),
        amount=sum(x.amount for x in lines),
        sha256=hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest(),
    )
