"""An invented week of requests at an invented title company, written as OTLP JSON from a fixed seed."""
import json
import random
from functools import lru_cache
from importlib.resources import files

TEAMS = {"order-desk": "Order desk", "document-store": "Document platform", "extraction": "Extraction AI",
         "model-gateway": "AI platform", "payee-check": "Wire safety", "title-rules": "Title rules",
         "audit-log": "Records"}
GATEWAY_TIMEOUT = 9000  # one default for every caller, set long enough for the drafts


def standards_text() -> str:
    return files("budgetdesk").joinpath("standards.yaml").read_text()


class _Request:
    def __init__(self, rng: random.Random, start_ms: int):
        self.rng, self.zero, self.trace, self.spans = rng, start_ms, f"{rng.getrandbits(128):032x}", []

    def add(self, parent, service, name, start, end, *, failed=False, attempt=None, tokens=None, kind=1) -> str:
        sid = f"{self.rng.getrandbits(64):016x}"
        attrs = []
        if attempt is not None:
            attrs.append({"key": "http.request.resend_count", "value": {"intValue": str(attempt)}})
        if failed:
            attrs.append({"key": "error.type", "value": {"stringValue": "timeout"}})
        if tokens:
            attrs += [{"key": "gen_ai.request.model", "value": {"stringValue": "atlas-large"}},
                      {"key": "gen_ai.usage.input_tokens", "value": {"intValue": str(tokens[0])}},
                      {"key": "gen_ai.usage.output_tokens", "value": {"intValue": str(tokens[1])}}]
        self.spans.append((service, {
            "traceId": self.trace, "spanId": sid, "parentSpanId": parent, "name": name, "kind": kind,
            "startTimeUnixNano": str((self.zero + start) * 1_000_000),
            "endTimeUnixNano": str((self.zero + end) * 1_000_000), "attributes": attrs,
            "status": {"code": 2} if failed else {}}))
        return sid

    def close(self, sid: str, end: int, failed: bool) -> None:
        span = next(s for _, s in self.spans if s["spanId"] == sid)
        span["endTimeUnixNano"] = str((self.zero + end) * 1_000_000)
        if failed:
            span["status"] = {"code": 2}


def _between(rng, low, high, tail=0.0, far=0) -> int:
    return rng.randint(high, far) if rng.random() < tail else round(rng.triangular(low, high, low + (high - low) / 3))


def _extract(req, root, name, at, first_stall, again_stall, answer) -> tuple[int, bool]:
    """Extraction tries twice, and the gateway below it tries twice each time: up to four model calls."""
    rng, first = req.rng, True
    for outer in range(2):
        sid = req.add(root, "extraction", name, at, at, attempt=outer)
        t = at + rng.randint(40, 110)
        for inner in range(2):
            stalled = rng.random() < (first_stall if first else again_stall)
            first = False
            took, tokens = (GATEWAY_TIMEOUT, (answer()[1][0], 0)) if stalled else answer()
            req.add(sid, "model-gateway", "chat atlas-large", t, t + took, failed=stalled, attempt=inner, tokens=tokens,
                    kind=3)
            t += took + (rng.randint(150, 250) if stalled and inner == 0 else 0)
            if not stalled:
                end = t + rng.randint(30, 120)
                req.close(sid, end, False)
                return end, True
        req.close(sid, t + 20, True)
        at = t + 20 + rng.randint(80, 160)
    return t + 20, False


def _clear_to_close(rng, start) -> _Request:
    req = _Request(rng, start)
    root = req.add("", "order-desk", "POST clear-to-close", 0, 0, kind=2)
    t = rng.randint(30, 80)
    end = t + _between(rng, 250, 850, 0.02, 1100)
    req.add(root, "document-store", "find closing package", t, end)

    def answer():
        return _between(rng, 1300, 2700, 0.01, 3600), (rng.randint(3200, 5200), rng.randint(110, 190))

    t, ok = _extract(req, root, "read wire instructions", end + 10, 0.075, 0.12, answer)
    if ok:
        end = t + 15 + _between(rng, 600, 1500, 0.01, 1900)
        req.add(root, "payee-check", "match payee account", t + 15, end)
        t = end + 10 + _between(rng, 800, 1700, 0.02, 1900)
        req.add(root, "title-rules", "check open requirements", end + 10, t)
    end = t + rng.randint(40, 120)
    req.close(root, end, not ok)
    req.add(root, "audit-log", "record decision", end - 5, end + rng.randint(300, 2500), kind=5)
    return req


def _commitment_draft(rng, start) -> _Request:
    req = _Request(rng, start)
    root = req.add("", "order-desk", "POST commitment-draft", 0, 0, kind=2)
    t = rng.randint(30, 80)
    end = t + _between(rng, 400, 1300)
    req.add(root, "document-store", "find prior title", t, end)

    def answer():
        return _between(rng, 4800, 8300), (rng.randint(14000, 24000), rng.randint(420, 700))

    t, ok = _extract(req, root, "read recorded liens", end + 10, 0.015, 0.03, answer)
    if ok:
        end = t + 15 + _between(rng, 900, 2200)
        req.add(root, "title-rules", "build exceptions list", t + 15, end)
        t = end
    end = t + rng.randint(40, 120)
    req.close(root, end, not ok)
    req.add(root, "audit-log", "record decision", end - 5, end + rng.randint(300, 2500), kind=5)
    return req


@lru_cache(maxsize=1)
def traces_text() -> str:
    rng = random.Random(22)
    begin = 1_772_442_000_000
    requests = [_clear_to_close(rng, begin + i * 1_100_000) for i in range(320)]
    requests += [_commitment_draft(rng, begin + 400_000 + i * 2_200_000) for i in range(160)]
    blocks: dict[str, list] = {}
    for r in requests:
        for service, span in r.spans:
            blocks.setdefault(service, []).append(span)
    return json.dumps({"resourceSpans": [
        {"resource": {"attributes": [{"key": "service.name", "value": {"stringValue": s}},
                                     {"key": "service.namespace", "value": {"stringValue": TEAMS[s]}}]},
         "scopeSpans": [{"scope": {"name": "sample"}, "spans": spans}]} for s, spans in blocks.items()]},
        separators=(",", ":"))
