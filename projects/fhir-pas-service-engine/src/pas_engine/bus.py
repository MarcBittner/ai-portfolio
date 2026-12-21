"""In-memory enterprise service bus and the PAS adaptor that sits between it and the AI service
engines: inbound bus event -> validate -> build FHIR PAS -> validate -> publish or dead-letter."""
from __future__ import annotations

import itertools
import time

from pas_engine.obs import Trace
from pas_engine.pas import (
    X12_278_CROSSWALK,
    build_pas_bundle,
    parse_claim_response,
    request_errors,
    validate_pas_bundle,
)

TOPICS = {
    "inbound": "pas.request.inbound",
    "outbound": "pas.request.outbound",
    "dlq": "pas.request.dlq",
    "response_in": "pas.response.inbound",
    "response_dlq": "pas.response.dlq",
    "decision": "pas.decision",
}


class ServiceBus:
    def __init__(self) -> None:
        self.log: list[dict] = []
        self._seq = itertools.count(1)
        self.stats = {"inbound": 0, "outbound": 0, "dead_lettered": 0, "duplicates": 0, "decisions": 0}

    def publish(self, topic: str, msg_type: str, correlation_id: str, payload: dict) -> dict:
        msg = {
            "message_id": f"msg-{next(self._seq):04d}",
            "topic": topic,
            "type": msg_type,
            "correlation_id": correlation_id,
            "published_at_ms": round(time.time() * 1000),
            "payload": payload,
        }
        self.log.append(msg)
        if len(self.log) > 200:
            self.log = self.log[-200:]
        return msg

    def reset(self) -> None:
        self.log.clear()
        self._seq = itertools.count(1)
        self.stats = dict.fromkeys(self.stats, 0)


class PasAdaptor:
    """Adaptor layer: bus message in, validated FHIR PAS payload out (or a dead-letter message)."""

    def __init__(self, bus: ServiceBus) -> None:
        self.bus = bus
        self._seen: set[str] = set()

    def reset(self) -> None:
        self._seen.clear()

    def ingest(self, event: dict) -> dict:
        trace = Trace()
        req = event.get("request") if isinstance(event.get("request"), dict) else event
        correlation = str(event.get("correlation_id") or req.get("request_id") or "unknown")
        event_id = str(event.get("event_id") or correlation)
        with trace.span("bus.receive", topic=TOPICS["inbound"], correlation_id=correlation):
            self.bus.stats["inbound"] += 1
        if event_id in self._seen:
            self.bus.stats["duplicates"] += 1
            return {
                "accepted": False, "duplicate": True, "errors": [], "checks": [], "bundle": None,
                "crosswalk": [], "published": [], "dead_letter": None, "trace": trace.spans,
                "summary": f"duplicate event {event_id} ignored (idempotency key already processed)",
            }
        errors = request_errors(req)
        if errors:
            with trace.span("adaptor.dead_letter", errors=len(errors)):
                dlq = self.bus.publish(TOPICS["dlq"], "pas.request.rejected", correlation,
                                       {"request_id": req.get("request_id"), "source": event.get("source"),
                                        "errors": errors})
                self.bus.stats["dead_lettered"] += 1
            return {
                "accepted": False, "duplicate": False, "errors": errors, "checks": [], "bundle": None,
                "crosswalk": [], "published": [dlq], "dead_letter": dlq, "trace": trace.spans,
                "summary": f"rejected before payload build: {len(errors)} field error(s); sent to {TOPICS['dlq']}",
            }
        self._seen.add(event_id)
        with trace.span("adaptor.build_pas_bundle", request_id=req.get("request_id")):
            bundle = build_pas_bundle(req)
        with trace.span("adaptor.validate_pas", resources=len(bundle.get("entry") or [])):
            checks = validate_pas_bundle(bundle)
        failed = [c for c in checks if not c["pass"]]
        if failed:
            with trace.span("adaptor.dead_letter", errors=len(failed)):
                dlq = self.bus.publish(TOPICS["dlq"], "pas.request.rejected", correlation,
                                       {"request_id": req.get("request_id"), "violations": failed})
                self.bus.stats["dead_lettered"] += 1
            return {
                "accepted": False, "duplicate": False,
                "errors": [{"code": "PAS_VALIDATION", "detail": c["detail"]} for c in failed],
                "checks": checks, "bundle": bundle, "crosswalk": X12_278_CROSSWALK, "published": [dlq],
                "dead_letter": dlq, "trace": trace.spans,
                "summary": f"PAS payload failed {len(failed)} check(s); sent to {TOPICS['dlq']}",
            }
        with trace.span("bus.publish", topic=TOPICS["outbound"]):
            out = self.bus.publish(TOPICS["outbound"], "pas.request.bundle", correlation,
                                   {"request_id": req.get("request_id"), "bundle": bundle})
            self.bus.stats["outbound"] += 1
        return {
            "accepted": True, "duplicate": False, "errors": [], "checks": checks, "bundle": bundle,
            "crosswalk": X12_278_CROSSWALK, "published": [out], "dead_letter": None, "trace": trace.spans,
            "summary": f"built and validated a {len(bundle['entry'])}-resource PAS Bundle; published to {TOPICS['outbound']}",
        }

    def handle_response(self, bundle: dict) -> dict:
        trace = Trace()
        with trace.span("bus.receive", topic=TOPICS["response_in"]):
            pass
        with trace.span("adaptor.parse_claimresponse"):
            parsed = parse_claim_response(bundle)
        if not parsed["ok"] or not parsed["decision"]:
            with trace.span("adaptor.dead_letter", errors=len(parsed["errors"])):
                dlq = self.bus.publish(TOPICS["response_dlq"], "pas.response.rejected", "unknown",
                                       {"errors": parsed["errors"]})
                self.bus.stats["dead_lettered"] += 1
            return {"ok": False, "errors": parsed["errors"], "decision": None, "published": [dlq], "trace": trace.spans}
        decision = parsed["decision"]
        with trace.span("bus.publish", topic=TOPICS["decision"]):
            msg = self.bus.publish(TOPICS["decision"], "pas.decision", decision["request_id"], decision)
            self.bus.stats["decisions"] += 1
        return {"ok": True, "errors": [], "decision": decision, "published": [msg], "trace": trace.spans}
