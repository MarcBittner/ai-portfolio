"""Small traces written by hand, in milliseconds, exported as OTLP JSON."""
import json

BASE = 1_700_000_000_000


def attr(key, value):
    if isinstance(value, bool):
        return {"key": key, "value": {"boolValue": value}}
    if isinstance(value, int):
        return {"key": key, "value": {"intValue": str(value)}}
    return {"key": key, "value": {"stringValue": value}}


def span(sid, parent, step, start, end, failed=False, attempt=None, trace="t1", model=None, tokens=(0, 0), kind=1):
    service, name = step.split("/", 1)
    attrs = []
    if attempt is not None:
        attrs.append(attr("http.request.resend_count", attempt))
    if model:
        attrs += [attr("gen_ai.request.model", model), attr("gen_ai.usage.input_tokens", tokens[0]),
                  attr("gen_ai.usage.output_tokens", tokens[1])]
    return service, {"traceId": trace, "spanId": f"{trace}-{sid}", "parentSpanId": f"{trace}-{parent}" if parent else "",
                     "name": name, "kind": kind, "startTimeUnixNano": str((BASE + start) * 1_000_000),
                     "endTimeUnixNano": str((BASE + end) * 1_000_000), "attributes": attrs,
                     "status": {"code": 2} if failed else {}}


def otlp(*spans):
    by_service = {}
    for service, s in spans:
        by_service.setdefault(service, []).append(s)
    return json.dumps({"resourceSpans": [
        {"resource": {"attributes": [attr("service.name", k), attr("service.namespace", k + " team")]},
         "scopeSpans": [{"spans": v}]} for k, v in by_service.items()]})
