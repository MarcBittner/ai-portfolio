"""Deterministic summons reader. Every value carries a confidence and the text span it came from."""

import re
from dataclasses import asdict, dataclass
from datetime import date

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}  # fmt: skip

STATE_NAMES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
    "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
    "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
    "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
    "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC",
    "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX",
    "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV",
    "wisconsin": "WI", "wyoming": "WY",
}  # fmt: skip
STATE_CODES = set(STATE_NAMES.values())

DATE_RE = re.compile(
    r"(?P<iso>\d{4}-\d{2}-\d{2})"
    r"|(?P<slash>\d{1,2}/\d{1,2}/\d{4})"
    r"|(?P<mdy>(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4})"
    r"|(?P<dmy>\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?\s+\d{4})",
    re.I,
)
MONEY_RE = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})+(?:\.\d{2})?|\d+(?:\.\d{2})?)")
FEE_WORDS = re.compile(r"fee|cost|interest|attorney|filing|surcharge", re.I)


@dataclass
class Field:
    name: str
    value: str | None
    confidence: float
    method: str
    span: str = ""
    reason: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def parse_date(s: str) -> tuple[date, bool] | None:
    """First date in `s` and whether its reading is ambiguous (M/D vs D/M)."""
    m = DATE_RE.search(s)
    if not m:
        return None
    try:
        if m.group("iso"):
            return date.fromisoformat(m.group("iso")), False
        if m.group("slash"):
            a, b, y = (int(x) for x in m.group("slash").split("/"))
            return date(y, a, b), a <= 12 and b <= 12 and a != b
        parts = re.sub(r"(st|nd|rd|th)\b|[.,]", "", m.group(0).lower(), flags=re.I).split()
        if m.group("mdy"):
            return date(int(parts[2]), MONTHS[parts[0][:3]], int(parts[1])), False
        return date(int(parts[2]), MONTHS[parts[1][:3]], int(parts[0])), False
    except (ValueError, KeyError):
        return None


def money(s: str) -> float:
    return float(s.replace(",", ""))


def _snip(text: str, start: int, end: int) -> str:
    return " ".join(text[max(0, start - 10) : end + 10].split())


def _court_and_state(text: str) -> tuple[Field, Field]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()][:10]
    court = next((ln for ln in lines if re.search(r"\b(court|ct)\b", ln, re.I)), None)
    if court is None:
        return (Field("court", None, 0.0, "missing", reason="no court line in the header"),
                Field("state", None, 0.0, "missing", reason="no court line in the header"))  # fmt: skip
    scope = court + " " + " ".join(lines[:4])
    low = scope.lower()
    code = next((c for n, c in STATE_NAMES.items() if re.search(rf"\b{n}\b", low)), None)
    if code is None:
        m = re.search(r",\s*([A-Z]{2})\b", scope)
        code = m.group(1) if m and m.group(1) in STATE_CODES else None
    cf = Field("court", court, 0.95, "label", court)
    if code is None:
        return cf, Field("state", None, 0.0, "missing", court, "court line names no state")
    return cf, Field("state", code, 0.95, "label", court)


def _amount(text: str) -> Field:
    labelled = re.search(
        r"(?:total\s+(?:amount\s+)?(?:claimed|due|demanded|owed)|amount\s+(?:claimed|demanded|sought|alleged)"
        r"|claim(?:ed)?\s+amount|plaintiff\s+seeks|judgment\s+(?:in\s+the\s+amount\s+)?of)[^$\n]{0,40}"
        r"\$\s?(\d{1,3}(?:,\d{3})+(?:\.\d{2})?|\d+(?:\.\d{2})?)",
        text,
        re.I,
    )
    if labelled:
        return Field("amount", f"{money(labelled.group(1)):.2f}", 0.95, "label", _snip(text, *labelled.span()))
    cands = []
    for m in MONEY_RE.finditer(text):
        if not FEE_WORDS.search(text[max(0, m.start() - 28) : m.start()]):
            cands.append((money(m.group(1)), m))
    if not cands:
        return Field("amount", None, 0.0, "missing", reason="no dollar amount in the text")
    val, m = max(cands, key=lambda c: c[0])
    if len({v for v, _ in cands}) == 1:
        return Field("amount", f"{val:.2f}", 0.7, "heuristic", _snip(text, *m.span()), "only one dollar figure")
    return Field("amount", f"{val:.2f}", 0.45, "heuristic", _snip(text, *m.span()),
                 f"{len({v for v, _ in cands})} dollar figures, no label says which is the claim; took the largest")  # fmt: skip


def _date_after(text: str, pattern: str, width: int = 60):
    m = re.search(pattern, text, re.I)
    if not m:
        return None
    parsed = parse_date(text[m.end() : m.end() + width])
    return (parsed, m) if parsed else None


def _served(text: str) -> Field:
    strict = _date_after(text, r"(?:date\s+served|served(?:\s+on)?|service\s+date|date\s+of\s+service)\s*[:\-]?")
    loose = None if strict else _date_after(text, r"(?:received|handed|delivered|got)\b[^.\n]{0,40}?\b(?:on|:)")
    hit = strict or loose
    if not hit:
        return Field("served_date", None, 0.0, "missing", reason="no service date found")
    (d, ambiguous), m = hit
    span = _snip(text, m.start(), m.end() + 20)
    if ambiguous:
        return Field(
            "served_date", d.isoformat(), 0.55, "heuristic", span, "slash date could be month/day or day/month"
        )
    return Field("served_date", d.isoformat(), 0.95 if strict else 0.6, "label" if strict else "heuristic", span,
                 "" if strict else "no 'served' label; read from 'received' wording")  # fmt: skip


def _last_payment(text: str) -> Field:
    hit = _date_after(
        text,
        r"last\s+(?:payment|paid|activity)[^.\n]{0,40}?(?=\d|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec))",
        50,
    )
    if not hit:
        return Field(
            "last_payment", None, 0.0, "missing", reason="no last-payment date; limitation period cannot be checked"
        )
    (d, ambiguous), m = hit
    return Field(
        "last_payment", d.isoformat(), 0.55 if ambiguous else 0.9, "label", _snip(text, m.start(), m.end() + 20)
    )


def _service_method(text: str) -> Field:
    for method, pat in (
        ("posting", r"posted|posting|nailed|taped"),
        ("substitute", r"left with|household|co-?resident|substitute|roommate|spouse"),
        ("mail", r"by mail|certified mail|mailed"),
        ("personal", r"personally|in person|hand[- ]delivered|handed (?:to )?(?:me|defendant)"),
    ):
        m = re.search(pat, text, re.I)
        if m:
            return Field("service_method", method, 0.9, "label", _snip(text, *m.span()))
    return Field("service_method", "unknown", 0.3, "heuristic", reason="no wording about how the papers were delivered")


def _plaintiff(text: str) -> tuple[Field, Field]:
    m = re.search(r"Plaintiff\s*:\s*(.+)", text) or re.search(
        r"(?m)^\s*([A-Z][^\n,]{2,70}?),?\s+(?:Plaintiff|PLAINTIFF)\b", text
    )
    if not m:
        return (Field("plaintiff", None, 0.0, "missing", reason="no plaintiff named"),
                Field("plaintiff_type", "unknown", 0.3, "heuristic"))  # fmt: skip
    name = m.group(1).strip().rstrip(",.")
    if re.search(
        r"funding|capital|portfolio|recovery|asset|receivable|acceptance|collection|assignee|holdings", name, re.I
    ) or re.search(r"assignee of|assigned to", text, re.I):
        kind = "debt_buyer"
    elif re.search(r"bank|credit union|card services|financial", name, re.I):
        kind = "original_creditor"
    else:
        return Field("plaintiff", name, 0.9, "label", name), Field("plaintiff_type", "unknown", 0.4, "heuristic", name)
    return Field("plaintiff", name, 0.9, "label", name), Field("plaintiff_type", kind, 0.85, "heuristic", name)


def _defendant_state(text: str) -> Field:
    for ln in text.splitlines():
        if re.search(r"defendant|respondent|resid|address", ln, re.I):
            m = re.search(r"\b([A-Z]{2})\s+\d{5}\b", ln)
            if m and m.group(1) in STATE_CODES:
                return Field("defendant_state", m.group(1), 0.9, "label", ln.strip())
    return Field("defendant_state", None, 0.0, "missing")


def _attached(text: str, doc: str) -> bool:
    for ln in text.splitlines():
        if (
            re.search(doc, ln, re.I)
            and re.search(r"attached|exhibit|enclosed", ln, re.I)
            and not re.search(r"\bno\b|not\s+(?:attached|included|provided)|missing", ln, re.I)
        ):
            return True
    return False


def extract(text: str) -> dict[str, Field]:
    court, state = _court_and_state(text)
    plaintiff, ptype = _plaintiff(text)
    fields = [
        court, state, plaintiff, ptype, _amount(text), _served(text), _service_method(text), _last_payment(text),
        _defendant_state(text),
    ]  # fmt: skip
    cn = re.search(r"case\s*(?:no\.?|number|#)\s*[:.]?\s*([A-Z0-9][A-Z0-9-]{3,})", text, re.I)
    fields.append(Field("case_number", cn.group(1) if cn else None, 0.95 if cn else 0.0, "label" if cn else "missing"))
    flags = {
        "assignment_attached": _attached(text, r"assignment|chain of title|bill of sale"),
        "itemized_attached": _attached(text, r"itemi[sz]ed|account statement|billing statement"),
        "bankruptcy_mentioned": bool(re.search(r"bankruptcy|chapter\s+(?:7|13)", text, re.I)),
        "military_mentioned": bool(re.search(r"active duty|servicemember|military service", text, re.I)),
    }
    for k, v in flags.items():
        fields.append(Field(k, "yes" if v else "no", 0.9, "label"))
    return {f.name: f for f in fields}
