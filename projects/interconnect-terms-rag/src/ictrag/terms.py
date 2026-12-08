"""Which document governs, and what each term is today. Code decides; no model is involved."""

import re
from dataclasses import asdict, dataclass
from datetime import date, datetime

from .ingest import Page

MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
DATE = rf"({MONTH} \d{{1,2}}, \d{{4}})"
MONEY = r"\$([\d,]+(?:\.\d+)?)"


@dataclass(frozen=True)
class Term:
    key: str
    label: str
    family: str
    pattern: str
    unit: str
    asks: tuple[str, ...]


TERMS = [
    Term("rent", "Annual rent per acre", "lease", rf"rent of {MONEY} per acre", "$/acre/yr", ("rent per acre", "current rent", "lease payment")),
    Term("escalator", "Rent escalator", "lease", r"increase by ([\d.]+)% per year", "%/yr", ("escalator", "escalation", "rent increase", "rent go up")),
    Term("lease_term", "Lease operating term", "lease", r"operating term of this Lease is (\d+) years", "years", ("lease term", "how long is the lease", "operating term")),
    Term("lessee_notice", "Lessee termination notice", "lease", r"Lessee may terminate [^.]*?on (\d+) days", "days", ("lessee terminate", "developer terminate", "notice to terminate")),
    Term("lessor_longstop", "Lessor termination longstop", "lease", rf"Lessor may terminate [^.]*?by {DATE}", "date", ("lessor terminate", "landowner terminate", "landowner walk away", "longstop")),
    Term("in_service", "In-service date", "interconnection", rf"In-Service Date is {DATE}", "date", ("in-service date", "in service date", "energize")),
    Term("ic_cod", "Interconnection COD milestone", "interconnection", rf"interconnection Commercial Operation Date is {DATE}", "date", ("interconnection commercial operation", "interconnection cod", "interconnection milestone")),
    Term("security", "Network upgrade security", "interconnection", rf"network upgrade security of {MONEY}", "$", ("network upgrade security", "upgrade security", "interconnection security", "deposit for upgrades")),
    Term("guaranteed_cod", "PPA guaranteed COD", "ppa", rf"Guaranteed Commercial Operation Date of {DATE}", "date", ("guaranteed commercial operation", "guaranteed cod", "ppa deadline", "offtake deadline")),
    Term("delay_damages", "PPA delay damages", "ppa", rf"delay damages of {MONEY} per MW per day", "$/MW/day", ("delay damages", "liquidated damages", "penalty for late")),
    Term("price", "PPA contract price", "ppa", rf"contract price of {MONEY} per MWh", "$/MWh", ("contract price", "ppa price", "price per mwh")),
    Term("ppa_term", "PPA delivery term", "ppa", r"delivery term of this agreement is (\d+) years", "years", ("delivery term", "ppa term", "offtake term")),
    Term("outside_date", "PPA outside date", "ppa", rf"Buyer may terminate [^.]*?by {DATE}", "date", ("outside date", "buyer terminate", "offtaker terminate")),
    Term("permit_expiry", "Use permit expiry", "permit", rf"permit expires on {DATE}", "date", ("permit expire", "permit expiry", "permit lapse")),
    Term("decom_security", "Decommissioning security", "permit", rf"decommissioning security of {MONEY}", "$", ("decommissioning security", "decommissioning bond", "removal bond")),
]
BY_KEY = {t.key: t for t in TERMS}


def family(doc: str) -> str:
    if "lease" in doc:
        return "lease"
    if "interconnection" in doc:
        return "interconnection"
    return {"ppa": "ppa", "use-permit": "permit"}.get(doc, "title")


def _parse(d: str) -> date:
    return datetime.strptime(d, "%B %d, %Y").date()


def catalog(pages: tuple[Page, ...]) -> dict[str, dict]:
    """Per document: family, execution status, effective date, duplicate-of."""
    docs: dict[str, list[Page]] = {}
    for p in pages:
        docs.setdefault(p.doc, []).append(p)
    out: dict[str, dict] = {}
    seen: dict[str, str] = {}
    for doc, ps in sorted(docs.items()):
        text = " ".join(p.text for p in ps)
        m = re.search(rf"(?:Effective|Proposed) [Dd]ate: {DATE}", text)
        fingerprint = re.sub(r"\W", "", text.lower())
        out[doc] = {
            "family": family(doc),
            "executed": bool(re.search(r"Status: EXECUTED", text)),
            "effective": _parse(m.group(1)).isoformat() if m else "",
            "duplicate_of": seen.get(fingerprint, ""),
            "pages": len(ps),
            "ocr": next((p.ocr for p in ps if p.ocr), ""),
        }
        seen.setdefault(fingerprint, doc)
    return out


def mentions(pages: tuple[Page, ...], key: str) -> list[dict]:
    term = BY_KEY[key]
    found = []
    for p in pages:
        if family(p.doc) != term.family:
            continue
        m = re.search(term.pattern, p.text)
        if not m:
            continue
        start = max(p.text.rfind(". ", 0, m.start()) + 2, 0) if ". " in p.text[: m.start()] else 0
        end = re.compile(r"\.(?=\s|$)").search(p.text, m.end())
        found.append({
            "doc": p.doc, "page": p.number, "value": value_of(term, m.group(1)),
            "span": [start, end.end() if end else len(p.text)],
            "quote": p.text[start: end.end() if end else len(p.text)],
        })
    return found


def value_of(term: Term, raw: str) -> str:
    if term.unit == "date":
        return _parse(raw).isoformat()
    return raw.replace(",", "")


@dataclass
class Rules:
    """The switches a bad change would flip; all True is the shipped pipeline."""

    drop_drafts: bool = True
    apply_amendments: bool = True
    read_scans: bool = True


def resolve(pages: tuple[Page, ...], key: str, rules: Rules | None = None) -> dict:
    rules = rules or Rules()
    docs = catalog(pages)
    if not rules.read_scans:
        pages = tuple(p for p in pages if not p.ocr)
    chain = []
    for m in mentions(pages, key):
        meta = docs[m["doc"]]
        if meta["duplicate_of"]:
            continue
        status = "superseded" if meta["executed"] or not rules.drop_drafts else "ignored: not signed"
        chain.append({**m, "effective": meta["effective"], "status": status})
    chain.sort(key=lambda m: m["effective"])
    # An unreadable date must not silently sort a signed amendment behind what it amends.
    if any(m["status"] == "superseded" and not m["effective"] for m in chain):
        for m in chain:
            m["status"] = "order unknown: expert review" if m["status"] == "superseded" else m["status"]
    live = [m for m in chain if m["status"] == "superseded"]
    if live:
        (live[-1] if rules.apply_amendments else live[0])["status"] = "governs"
    governing = next((m for m in chain if m["status"] == "governs"), None)
    return {"key": key, "label": BY_KEY[key].label, "unit": BY_KEY[key].unit,
            "found": governing is not None, "value": governing["value"] if governing else None,
            "citation": governing, "chain": chain, "rules": asdict(rules)}


def route(question: str) -> str | None:
    q = question.lower()
    hits = [(len(a), t.key) for t in TERMS for a in t.asks if a in q]
    return max(hits)[1] if hits else None
