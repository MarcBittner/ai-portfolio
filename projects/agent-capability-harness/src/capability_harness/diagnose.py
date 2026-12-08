"""Model reads a trace and names the cause. Code rejects a diagnosis that cites no real step."""

import re

from . import gateway

SYSTEM = (
    "You debug AI agent runs. From the trace, say in at most two sentences why the run passed or failed, "
    "cite the step as [step N], and name one fix."
)


def trace_text(run: dict) -> str:
    lines = [f"[step {s['step']}] context={s['context_chars']} chars; {s.get('action', 'request rejected')[:90]}" for s in run["steps"][-6:]]
    lines += [f"harness at step {e['step']}: {e['text'][:100]}" for e in run["events"][-3:]]
    return "\n".join(lines) + f"\nOutcome: {'passed' if run['passed'] else 'failed'}: {run['verdict'][:160]}"


def cited_ok(text: str, run: dict) -> bool:
    cited = {int(n) for n in re.findall(r"step\s*#?\s*(\d+)", text, re.I)}
    return bool(cited) and cited <= {s["step"] for s in run["steps"]}


def diagnose(run: dict, visitor: str = "") -> dict:
    rule = f"{run['verdict']} (see [step {run['steps'][-1]['step']}])."
    try:
        text, tier, label = gateway.chat(SYSTEM, trace_text(run), visitor, max_tokens=110)
    except gateway.GatewayError as exc:
        return {"text": rule, "source": f"rule summary, no model: {exc}", "accepted": False}
    if tier == "offline":
        return {"text": rule, "source": "rule summary: no model was available", "accepted": False}
    if not cited_ok(text, run):
        return {"text": rule, "source": f"rule summary: the model answer ({label or tier}) cited no real step and was rejected",
                "accepted": False, "rejected": text}
    return {"text": text, "source": label or tier, "accepted": True}
