"""Read OTLP JSON (one export, or the Collector's one export per line) into one call tree per request."""
import json
from collections import Counter
from dataclasses import dataclass, field

MAX_SPANS = 20_000
MAX_DEPTH = 60
MAX_CALLS = 600  # in one request; replaying compares every call with its earlier siblings
CLOCK_SLACK = 5.0  # milliseconds a call may stick out of its caller before we stop trusting the clocks


class BadInput(ValueError):
    """The reader's own input cannot be used; the message says what to change."""


@dataclass(slots=True)
class Span:
    id: str
    parent: str
    step: str
    team: str
    start: float
    end: float
    failed: bool
    attempt: int | None
    model: str
    tokens_in: int
    tokens_out: int
    trace: str
    kids: list = field(default_factory=list)
    background: list = field(default_factory=list)


def _attributes(raw, where: str) -> dict:
    out = {}
    for a in raw or []:
        try:
            (_, value), = a["value"].items()
            out[str(a["key"])] = value
        except (TypeError, KeyError, ValueError, AttributeError):
            raise BadInput(f"{where}: an attribute is not a key with one value.") from None
    return out


def _count(attrs: dict, key: str, where: str) -> int | None:
    if key not in attrs:
        return None
    try:
        n = int(attrs[key])
    except (TypeError, ValueError, OverflowError):
        n = -1
    if not 0 <= n < 10**9:
        raise BadInput(f"{where}: {key} must be a whole number, not {str(attrs[key])[:40]!r}.")
    return n


def _exports(text: str) -> list:
    if not text.strip():
        raise BadInput("The trace file is empty.")
    try:
        return [json.loads(text)]
    except (ValueError, RecursionError):
        pass
    try:
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    except (ValueError, RecursionError):
        raise BadInput("This is not JSON. Export the traces as OTLP JSON, one export or one per line.") from None


def _listed(value, name: str) -> list:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        raise BadInput(f"{name} must be a list of objects, as in an OTLP JSON export.")
    return value


def _raw_spans(text: str):
    for export in _exports(text):
        if not isinstance(export, dict) or "resourceSpans" not in export:
            raise BadInput("No resourceSpans found. This desk reads OpenTelemetry traces as OTLP JSON.")
        for block in _listed(export["resourceSpans"], "resourceSpans"):
            resource = block.get("resource") or {}
            if not isinstance(resource, dict):
                raise BadInput("resource must be an object.")
            attrs = _attributes(resource.get("attributes"), "A resource")
            for scope in _listed(block.get("scopeSpans"), "scopeSpans"):
                for raw in _listed(scope.get("spans"), "spans"):
                    yield attrs, raw


def _span(resource: dict, raw: dict) -> Span:
    try:
        where = f"Span {str(raw['spanId'])[:40]}"
        start, end = int(raw["startTimeUnixNano"]), int(raw["endTimeUnixNano"])
        trace, sid, name = str(raw["traceId"]), str(raw["spanId"]), str(raw["name"])
    except (KeyError, TypeError, ValueError):
        raise BadInput("A span lacks traceId, spanId, name, startTimeUnixNano or endTimeUnixNano.") from None
    attrs = _attributes(raw.get("attributes"), where)
    service = str(resource.get("service.name", "unknown service"))
    status = raw.get("status")
    code = status.get("code") if isinstance(status, dict) else None
    return Span(sid, str(raw.get("parentSpanId") or ""), f"{service}/{name}",
                str(resource.get("service.namespace") or service), start, end, code in (2, "STATUS_CODE_ERROR"),
                _count(attrs, "http.request.resend_count", where), str(attrs.get("gen_ai.request.model", "")),
                _count(attrs, "gen_ai.usage.input_tokens", where) or 0,
                _count(attrs, "gen_ai.usage.output_tokens", where) or 0, trace)


def _problem(spans: dict[str, Span]) -> str:
    """Link one request's spans into a tree in place. Returns why it cannot be used, or nothing."""
    roots = [s for s in spans.values() if not s.parent]
    if len(spans) > MAX_CALLS:
        return f"it has more than {MAX_CALLS} calls"
    if any(s.end < s.start for s in spans.values()):
        return "a span ends before it starts"
    if not roots:
        return "the request's first span is missing"
    if len(roots) > 1:
        return "the request has more than one first span"
    zero = roots[0].start
    for s in spans.values():
        s.start, s.end = (s.start - zero) / 1e6, (s.end - zero) / 1e6
    for s in spans.values():
        if not s.parent:
            continue
        caller = spans.get(s.parent)
        if caller is None:
            return "a caller's span is missing"
        if s.start < caller.start - CLOCK_SLACK:
            return "a call starts before its caller, so the clocks disagree"
        (caller.background if s.end > caller.end + CLOCK_SLACK else caller.kids).append(s)
    level, seen, depth = [roots[0]], 0, 0
    while level:
        depth, seen = depth + 1, seen + len(level)
        if depth > MAX_DEPTH:
            return f"calls are nested more than {MAX_DEPTH} deep"
        below = []
        for s in level:
            for k in s.kids:
                k.start = max(k.start, s.start)
                k.end = max(k.start, min(k.end, s.end))
            s.kids.sort(key=lambda k: (k.start, k.end))
            below += s.kids + s.background
        level = below
    return "" if seen == len(spans) else "its spans call each other in a loop"


def parse(text: str) -> tuple[list[Span], dict[str, int]]:
    """Returns the first span of each usable request, and how many were left out for which reason."""
    requests: dict[str, dict[str, Span]] = {}
    for n, (resource, raw) in enumerate(_raw_spans(text), 1):
        if n > MAX_SPANS:
            raise BadInput(f"More than {MAX_SPANS:,} spans. Send a shorter period or a sample.")
        s = _span(resource, raw)
        requests.setdefault(s.trace, {}).setdefault(s.id, s)
    if not requests:
        raise BadInput("The export holds no spans.")
    good, skipped = [], Counter()
    for spans in requests.values():
        why = _problem(spans)
        if why:
            skipped[why] += 1
        else:
            good.append(next(s for s in spans.values() if not s.parent))
    return good, dict(skipped)
