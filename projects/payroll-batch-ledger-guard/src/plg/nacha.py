"""Fixed-width ACH (NACHA) file: build, parse, validate. Amounts are integer cents."""
from __future__ import annotations

from dataclasses import dataclass

RECORD_LEN = 94


@dataclass(frozen=True)
class Entry:
    routing: str
    account: str
    amount_cents: int
    name: str
    trace: str


@dataclass(frozen=True)
class Issue:
    code: str
    line: int
    message: str


def check_digit_ok(routing: str) -> bool:
    if len(routing) != 9 or not routing.isdigit():
        return False
    d = [int(c) for c in routing]
    return (3 * (d[0] + d[3] + d[6]) + 7 * (d[1] + d[4] + d[7]) + (d[2] + d[5] + d[8])) % 10 == 0


def with_check_digit(first8: str) -> str:
    d = [int(c) for c in first8]
    s = 3 * (d[0] + d[3] + d[6]) + 7 * (d[1] + d[4] + d[7]) + (d[2] + d[5])
    return first8 + str((10 - s % 10) % 10)


def entry_hash(entries: list[Entry]) -> int:
    return sum(int(e.routing[:8]) for e in entries) % 10**10


def _pad(s: str, n: int) -> str:
    return s[:n].ljust(n)


def build_file(entries: list[Entry], company: str = "ACME PAYROLL", origin_routing: str = "091000019") -> str:
    lines = [
        "101" + _pad(" " + origin_routing, 10) + _pad(" 091000019", 10) + _pad("261220" + "0900", 10) + "A094101" + _pad("ORIGIN BANK", 23) + _pad("DEST BANK", 23) + _pad("", 8),
        "5220" + _pad(company, 16) + _pad("", 20) + _pad("1234567890", 10) + "PPD" + _pad("PAYROLL", 10) + _pad("", 6) + _pad("261221", 6) + "   1" + origin_routing[:8] + "0000001",
    ]
    for e in entries:
        lines.append("622" + e.routing + _pad(e.account, 17) + f"{e.amount_cents:010d}" + _pad("", 15) + _pad(e.name, 22) + "  0" + _pad(e.trace, 15))
    total = sum(e.amount_cents for e in entries)
    h = entry_hash(entries)
    lines.append(f"8220{len(entries):06d}{h:010d}{0:012d}{total:012d}" + _pad("1234567890", 10) + _pad("", 25) + origin_routing[:8] + "0000001")
    lines.append(f"9000001000001{len(entries):08d}{h:010d}{0:012d}{total:012d}")
    return "\n".join(_pad(ln, RECORD_LEN) for ln in lines) + "\n"


def parse(text: str) -> tuple[list[Entry], list[Issue]]:
    issues: list[Issue] = []
    entries: list[Entry] = []
    ctl_count = ctl_hash = ctl_credit = None
    seen_header = seen_control = False
    lines = [ln for ln in text.split("\n") if ln.strip() != ""]
    for i, ln in enumerate(lines, 1):
        if len(ln) != RECORD_LEN:
            issues.append(Issue("RECORD_LENGTH", i, f"record is {len(ln)} characters, expected {RECORD_LEN}"))
            continue
        t = ln[0]
        if t == "5":
            seen_header = True
        elif t == "6":
            e = Entry(ln[3:12], ln[12:29].strip(), 0, ln[54:76].strip(), ln[79:94].strip())
            amt = ln[29:39]
            if not amt.isdigit():
                issues.append(Issue("AMOUNT_FORMAT", i, "amount is not numeric"))
                continue
            e = Entry(e.routing, e.account, int(amt), e.name, e.trace)
            if not check_digit_ok(e.routing):
                issues.append(Issue("ROUTING_CHECK_DIGIT", i, f"routing {e.routing} fails the 3-7-1 check digit"))
            if e.amount_cents <= 0:
                issues.append(Issue("AMOUNT_NOT_POSITIVE", i, "credit amount must be greater than zero"))
            if ln[1:3] != "22":
                issues.append(Issue("TRANSACTION_CODE", i, "only checking credits (22) are accepted in a payroll batch"))
            entries.append(e)
        elif t == "8":
            seen_control = True
            ctl_count, ctl_hash, ctl_credit = int(ln[4:10]), int(ln[10:20]), int(ln[32:44])
    if not seen_header:
        issues.append(Issue("MISSING_BATCH_HEADER", 0, "no batch header record"))
    if not seen_control:
        issues.append(Issue("MISSING_BATCH_CONTROL", 0, "no batch control record"))
    else:
        if ctl_count != len(entries):
            issues.append(Issue("ENTRY_COUNT", 0, f"control says {ctl_count} entries, file has {len(entries)}"))
        if ctl_hash != entry_hash(entries):
            issues.append(Issue("ENTRY_HASH", 0, f"control hash {ctl_hash} but entries hash to {entry_hash(entries)}"))
        total = sum(e.amount_cents for e in entries)
        if ctl_credit != total:
            issues.append(Issue("CREDIT_TOTAL", 0, f"control credit total {ctl_credit} but entries sum to {total}"))
    seen_traces: set[str] = set()
    for e in entries:
        if e.trace in seen_traces:
            issues.append(Issue("DUPLICATE_TRACE", 0, f"trace {e.trace} appears twice"))
        seen_traces.add(e.trace)
    return entries, issues
