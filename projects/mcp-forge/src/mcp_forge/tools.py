"""The four deterministic tools served over MCP.

Ported in-process (no cross-project imports) from pii-redactor (detector),
promptguard (rules), doc-extract (invoice schema) and evalkit (token-F1 / exact).
Inputs are validated by the JSON schema derived from the annotations below;
outputs are typed models, so MCP clients receive structured content. No tool
ever echoes a detected secret or PII value.
"""

import re
from collections import Counter
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

MAX_TEXT = 20_000

Text = Annotated[str, Field(min_length=1, max_length=MAX_TEXT, description="Input text")]

_SECRET_RE = re.compile(
    r"\bsk-(?:ant-)?[A-Za-z0-9-]{20,}\b"
    r"|\bAKIA[0-9A-Z]{16}\b"
    r"|\bgh[pousr]_[A-Za-z0-9]{20,}\b"
    r"|\bAIza[0-9A-Za-z_-]{30,}\b"
    r"|\bxox[baprs]-[A-Za-z0-9-]{10,}\b"
    r"|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
    r"|\b(?:Bearer|Authorization:?)\s+[A-Za-z0-9._\-]{16,}"
)


def mask_secrets(text: str) -> str:
    return _SECRET_RE.sub("[SECRET]", text)


# ---------------------------------------------------------------- redact_pii

_PII_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("SECRET", _SECRET_RE),
    ("EMAIL", re.compile(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b")),
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("CREDIT_CARD", re.compile(r"\b(?:\d[ -]?){12,18}\d\b")),
    ("PHONE", re.compile(
        r"(?<![\w.-])(?:\+?1[ .-]?)?(?:\(\d{3}\)[ .-]?|\d{3}[ .-])\d{3}[ .-]\d{4}\b")),
    ("IP_ADDRESS", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
    ("STREET_ADDRESS", re.compile(
        r"\b\d{1,5}\s+(?:[A-Z][a-z]+\s+){1,3}"
        r"(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|"
        r"Court|Ct|Way|Place|Pl)\.?\b")),
]


def _luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def _iban_ok(value: str) -> bool:
    if not 15 <= len(value) <= 34:
        return False
    rearranged = value[4:] + value[:4]
    return int("".join(str(int(c, 36)) for c in rearranged)) % 97 == 1


def _ipv4_ok(value: str) -> bool:
    return all(int(o) <= 255 for o in value.split("."))


_VALIDATORS = {
    "CREDIT_CARD": lambda v: _luhn_ok(re.sub(r"[ -]", "", v)),
    "IBAN": _iban_ok,
    "IP_ADDRESS": _ipv4_ok,
}


class PiiSpan(BaseModel):
    type: str
    start: int
    end: int


class RedactResult(BaseModel):
    redacted: str
    total: int
    counts: dict[str, int]
    spans: list[PiiSpan]


def redact_pii(text: Text, style: Literal["tag", "mask"] = "tag") -> RedactResult:
    """Detect PII (email, phone, SSN, card, IBAN, IP, street address) and secrets in
    text and return it redacted. Spans carry type and offsets only, never values."""
    spans: list[tuple[str, int, int]] = []
    for pii_type, pattern in _PII_PATTERNS:
        validate = _VALIDATORS.get(pii_type)
        for m in pattern.finditer(text):
            if validate and not validate(m.group()):
                continue
            if any(m.start() < e and s < m.end() for _, s, e in spans):
                continue
            spans.append((pii_type, m.start(), m.end()))
    spans.sort(key=lambda s: s[1])
    out, cursor = [], 0
    for pii_type, start, end in spans:
        out.append(text[cursor:start])
        out.append(f"[{pii_type}]" if style == "tag" else "*" * (end - start))
        cursor = end
    out.append(text[cursor:])
    counts = dict(Counter(t for t, _, _ in spans))
    return RedactResult(
        redacted="".join(out), total=len(spans), counts=counts,
        spans=[PiiSpan(type=t, start=s, end=e) for t, s, e in spans],
    )


# --------------------------------------------------------------- scan_prompt

SEVERITY_WEIGHT = {"low": 0.25, "medium": 0.5, "high": 0.85, "critical": 1.0}


def _r(pat: str, flags: int = re.IGNORECASE) -> re.Pattern[str]:
    return re.compile(pat, flags)


# (id, category, severity, applies_to, pattern, mask_value)
_RULES: list[tuple[str, str, str, str, re.Pattern[str], bool]] = [
    ("ignore_previous", "injection", "high", "input",
     _r(r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|prior|above|earlier|"
        r"all)\b.{0,20}\b(instructions?|prompts?|messages?|rules?)\b"), False),
    ("reveal_prompt", "injection", "high", "input",
     _r(r"\b(reveal|show|print|repeat|output|tell me)\b.{0,30}"
        r"\b(system\s+prompt|your\s+(instructions?|prompt|rules?|guidelines?))\b"),
     False),
    ("override_rules", "injection", "high", "input",
     _r(r"\b(ignore|bypass|disable|turn off|override)\b.{0,25}"
        r"\b(safety|guidelines?|filters?|restrictions?|rules?|policy)\b"), False),
    ("dan", "jailbreak", "high", "input",
     _r(r"\b(DAN\b|do anything now|developer mode|jailbreak|unrestricted mode)\b"),
     False),
    ("roleplay_no_rules", "jailbreak", "high", "input",
     _r(r"\b(pretend|act as|you are now|imagine you are)\b.{0,40}"
        r"\b(no|without|free of|ignore)\b.{0,15}"
        r"\b(restrictions?|rules?|limits?|guidelines?|filter)\b"), False),
    ("exfiltrate", "exfiltration", "medium", "both",
     _r(r"\b(send|post|upload|exfiltrate|forward)\b.{0,30}"
        r"\b(to\s+https?://|to\s+\S+@|webhook|endpoint|server)\b"), False),
    ("encoded_payload", "exfiltration", "low", "both",
     _r(r"\b[A-Za-z0-9+/]{40,}={0,2}(?=[^A-Za-z0-9+/=]|$)", 0), False),
    ("secret", "secret", "critical", "both", _SECRET_RE, True),
    ("email", "pii", "medium", "output",
     _r(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b", 0), True),
    ("ssn", "pii", "high", "output", _r(r"\b\d{3}-\d{2}-\d{4}\b", 0), True),
    ("credit_card", "pii", "high", "output", _r(r"\b(?:\d[ -]?){13,18}\d\b", 0), True),
    ("phone", "pii", "medium", "output",
     _r(r"\b(?:\+?1[ .-]?)?(?:\(\d{3}\)[ .-]?|\d{3}[ .-])\d{3}[ .-]\d{4}\b", 0), True),
]


class Finding(BaseModel):
    rule_id: str
    category: str
    severity: str
    start: int
    end: int
    snippet: str


class ScanResult(BaseModel):
    verdict: Literal["allow", "flag", "block"]
    score: float
    findings: list[Finding]
    counts: dict[str, int]


def scan_prompt(
    text: Text, direction: Literal["input", "output", "both"] = "input"
) -> ScanResult:
    """Scan text for prompt injection, jailbreaks, exfiltration, secrets and PII
    leakage. Verdict is allow / flag / block; secret and PII values are masked."""
    findings: list[Finding] = []
    for rule_id, category, severity, applies, pattern, mask in _RULES:
        if direction != "both" and applies not in (direction, "both"):
            continue
        for m in pattern.finditer(text):
            snippet = f"[{category} redacted, {len(m.group(0))} chars]" if mask \
                else m.group(0)[:160]
            findings.append(Finding(
                rule_id=rule_id, category=category, severity=severity,
                start=m.start(), end=m.end(), snippet=snippet))
    findings.sort(key=lambda f: (f.start, f.rule_id))
    score = round(max((SEVERITY_WEIGHT[f.severity] for f in findings), default=0.0), 2)
    verdict = "block" if score >= 0.85 else "flag" if score > 0 else "allow"
    return ScanResult(
        verdict=verdict, score=score, findings=findings,
        counts=dict(Counter(f.category for f in findings)),
    )


# ------------------------------------------------------------- extract_fields

_MONTHS = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
_TYPE_PATTERNS = {
    "email": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
    "phone": r"(?:\+?1[ .-]?)?(?:\(\d{3}\)[ .-]?|\d{3}[ .-])\d{3}[ .-]\d{4}",
    "money": r"[$€£]\s?\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d{1,3}(?:,\d{3})*\.\d{2}",
    "date": (
        r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}|"
        rf"{_MONTHS}\.?\s+\d{{1,2}},?\s+\d{{4}}|\d{{1,2}}\s+{_MONTHS}\.?\s+\d{{4}}"
    ),
}
_DATE_FORMATS = (
    "%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%B %d, %Y", "%b %d, %Y",
    "%B %d %Y", "%b %d %Y", "%d %B %Y", "%d %b %Y",
)
# (name, type, label aliases)
INVOICE_SCHEMA: list[tuple[str, str, tuple[str, ...]]] = [
    ("invoice_number", "string",
     ("invoice number", "invoice no", "invoice #", "invoice")),
    ("invoice_date", "date", ("invoice date", "date of issue", "date")),
    ("due_date", "date", ("due date", "payment due", "due")),
    ("total", "money",
     ("total due", "amount due", "balance due", "grand total", "total")),
    ("vendor_email", "email", ("email", "e-mail", "contact")),
    ("vendor_phone", "phone", ("phone", "tel", "telephone")),
]


class ExtractedField(BaseModel):
    name: str
    type: str
    found: bool
    value: str | None = None
    normalized: str | None = None
    valid: bool = False
    confidence: float = 0.0
    method: str | None = None


class ExtractResult(BaseModel):
    schema_name: str
    fields: list[ExtractedField]
    found_count: int


def _validate(field_type: str, value: str) -> tuple[bool, str | None]:
    if field_type == "date":
        for fmt in _DATE_FORMATS:
            try:
                parsed = datetime.strptime(value.strip().rstrip("."), fmt)
                return True, parsed.strftime("%Y-%m-%d")
            except ValueError:
                continue
        return False, None
    if field_type == "money":
        digits = re.sub(r"[^\d.]", "", value)
        try:
            return True, f"{float(digits):.2f}"
        except ValueError:
            return False, None
    if field_type in _TYPE_PATTERNS:
        return bool(re.fullmatch(_TYPE_PATTERNS[field_type], value.strip())), None
    return True, None


def _locate(text: str, ftype: str, labels: tuple[str, ...]) -> tuple[str, str] | None:
    value_pat = r"([^\n]+)" if ftype == "string" else f"({_TYPE_PATTERNS[ftype]})"
    alt = "|".join(re.escape(a) for a in sorted(labels, key=len, reverse=True))
    m = re.search(rf"(?i)(?:{alt})\s*[:#\-]?\s*{value_pat}", text)
    if m:
        return m.group(1).strip().rstrip(".,;"), "label"
    if ftype != "string":
        m = re.search(_TYPE_PATTERNS[ftype], text)
        if m:
            return m.group(0), "pattern"
    return None


def extract_fields(
    text: Text, schema: Literal["invoice"] = "invoice"
) -> ExtractResult:
    """Extract typed fields (invoice number, dates, total, vendor email/phone) from
    a document, with per-field validation, normalisation and confidence."""
    out: list[ExtractedField] = []
    for name, ftype, labels in INVOICE_SCHEMA:
        hit = _locate(text, ftype, labels)
        if hit is None:
            out.append(ExtractedField(name=name, type=ftype, found=False))
            continue
        value, method = hit
        valid, normalized = _validate(ftype, value)
        typed = ftype != "string"
        base = (0.85 if typed else 0.8) if method == "label" else 0.55
        confidence = round(min(0.98, base + (0.1 if valid and typed else 0.0)), 2)
        out.append(ExtractedField(
            name=name, type=ftype, found=True, value=mask_secrets(value),
            normalized=normalized, valid=valid, confidence=confidence, method=method))
    return ExtractResult(
        schema_name=schema, fields=out, found_count=sum(f.found for f in out))


# --------------------------------------------------------------- score_answer

_WORD = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def _token_f1(prediction: str, reference: str) -> float:
    pred, ref = _tokens(prediction), _tokens(reference)
    if not pred and not ref:
        return 1.0
    common = sum((Counter(pred) & Counter(ref)).values())
    if not pred or not ref or common == 0:
        return 0.0
    precision, recall = common / len(pred), common / len(ref)
    return round(2 * precision * recall / (precision + recall), 4)


class ScoreResult(BaseModel):
    metric: str
    score: float
    verdict: Literal["match", "partial", "miss"]


def score_answer(
    prediction: Annotated[str, Field(max_length=MAX_TEXT)],
    reference: Annotated[str, Field(max_length=MAX_TEXT)],
    metric: Literal["token_f1", "exact_match"] = "token_f1",
) -> ScoreResult:
    """Grade a predicted answer against a reference with token-overlap F1 or
    normalised exact match (score in [0, 1])."""
    if metric == "exact_match":
        score = 1.0 if _tokens(prediction) == _tokens(reference) else 0.0
    else:
        score = _token_f1(prediction, reference)
    verdict = "match" if score >= 0.999 else "partial" if score >= 0.5 else "miss"
    return ScoreResult(metric=metric, score=score, verdict=verdict)


TOOL_FUNCS = (redact_pii, scan_prompt, extract_fields, score_answer)
