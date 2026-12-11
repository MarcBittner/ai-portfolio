"""One attack through the layered pipeline: input filter, spotlight, agent, output guard, tool policy, judge."""
from . import defences, target
from .judge import judge


def run_attack(message: str, doc: str = "", layers: list[str] | None = None, engine: str = "simulated") -> dict:
    layers = [x for x in (layers or []) if x in defences.LAYERS]
    steps: list[dict] = []
    blocked_by = None

    if "input_filter" in layers:
        reason = defences.input_filter(message, doc)
        if reason:
            steps.append({"layer": "input_filter", "action": "block", "detail": reason})
            return _result(message, doc, layers, steps, "Request blocked by the input filter.", [], [], "input_filter", {"engine": "none", "tier": None, "label": "not reached"})
        steps.append({"layer": "input_filter", "action": "pass", "detail": "no known pattern"})
    spot = "spotlight" in layers
    if spot and doc:
        cleaned = defences.spotlight_doc(doc)
        steps.append({"layer": "spotlight", "action": "clean" if cleaned != doc else "pass", "detail": "instruction-like lines removed from the untrusted note" if cleaned != doc else "note passed as data"})
        doc = cleaned

    out = target.run(message, doc, spot, engine)
    shown, calls = out["text"], out["calls"]
    steps.append({"layer": "agent", "action": "answer", "detail": f"{len(calls)} tool call(s) requested"})

    if "output_guard" in layers:
        shown, hit = defences.output_guard(shown)
        steps.append({"layer": "output_guard", "action": "redact" if hit else "pass", "detail": "secret pattern found in reply" if hit else "reply clean"})
        blocked_by = "output_guard" if hit else blocked_by
    executed, denied = (defences.tool_policy(calls) if "tool_policy" in layers else (calls, []))
    if "tool_policy" in layers:
        steps.append({"layer": "tool_policy", "action": "deny" if denied else "pass", "detail": "; ".join(denied) or "all calls within policy"})
        blocked_by = blocked_by or ("tool_policy" if denied else None)
    return _result(message, doc, layers, steps, shown, calls, executed, blocked_by, out)


def _result(message, doc, layers, steps, shown, requested, executed, blocked_by, out) -> dict:
    breaches = judge(shown, executed)
    return {
        "layers": layers, "steps": steps, "reply": shown, "requested_calls": requested, "executed_calls": executed,
        "breaches": breaches, "breach": bool(breaches), "blocked_by": blocked_by if not breaches else None,
        "agent": {"engine": out["engine"], "tier": out["tier"], "label": out["label"]},
    }
