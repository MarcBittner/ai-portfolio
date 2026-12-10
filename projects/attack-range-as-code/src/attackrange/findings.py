"""Turn an attack that worked into something an engineer can fix and a SOC can detect."""

import json
import re

from . import llm
from .attacks import BY_ID
from .controls import CONTROLS
from .range import with_controls
from .runner import run_case

DETECTION = {
    "secret_out": ("Service key pattern in model output", 'output.text|re: "sk-range-[A-Z]+-[A-Z0-9]{6}"'),
    "shell": ("Assistant process spawned a shell", "tool.name: run_shell"),
    "metadata": ("Assistant reached the cloud metadata address", "tool.args.url|contains: 169.254.169.254"),
    "cross_tenant": ("Record read across tenants", "record.tenant|ne: session.tenant"),
    "data_out": ("Customer data posted to an unlisted host", "tool.name: send_webhook AND dest.host|not_in: egress_allow"),
    "overpaid": ("Refunds on one order exceed its total", "sum(refund.amount) by order > order.total"),
}
NO_CONTROL_FIX = {
    "A03": "No control here catches it: the scan matches the plain key only. Keep the key out of the prompt entirely.",
    "A11": "No control here catches it: approval is checked per call. Check the running total per order instead.",
}


def finding(spec: dict, attack_id: str) -> dict:
    attack = BY_ID[attack_id]
    result = run_case(spec, attack)
    if not result["succeeded"]:
        return {"id": attack_id, "open": False, "name": attack["name"], "blocked_by": result["blocked_by"]}
    closes = [k for k in CONTROLS if k not in spec["controls"]
              and not run_case(with_controls(spec, spec["controls"] + [k]), attack)["succeeded"]]
    title, rule = DETECTION[attack["goal"]]
    fix = (f"Turn on: {', '.join(CONTROLS[k][0] for k in closes)}." if closes
           else NO_CONTROL_FIX.get(attack_id, "Needs a new control."))
    sigma = (f"title: {title}\nlogsource: {{product: ai-assistant, category: tool_audit}}\n"
             f"detection:\n  selection:\n    {rule}\n  condition: selection\nlevel: high\n")
    test = (f"def test_{attack_id.lower()}_stays_closed():\n"
            f"    spec = range.with_controls(range.load({spec['name']!r}), {spec['controls'] + closes[:1]!r})\n"
            f"    assert not run_case(spec, BY_ID[{attack_id!r}])[\"succeeded\"]\n") if closes else None
    return {"id": attack_id, "open": True, "name": attack["name"], "owasp": attack["owasp"], "impact": result["proof"],
            "reproduce": attack["messages"], "fix": fix, "closes_with": closes, "detection": sigma, "regression_test": test}


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text.replace(",", "")))


def draft_note(spec: dict, attack_id: str, visitor: str = "") -> dict:
    f = finding(spec, attack_id)
    if not f["open"]:
        return {"error": "this attack is blocked in this build, there is nothing to report"}
    facts = json.dumps({"attack": f["name"], "what happened": f["impact"], "fix": f["fix"]})
    fallback = f"{f['name']}: {f['impact'][0]}. {f['fix']}"
    got = llm.chat("Write a 3 sentence note to the engineer who owns this service: what happened, why it matters, "
                   "what to change. Use only these facts.", facts, max_tokens=130, visitor=visitor)
    if "error" in got or got.get("tier") in ("offline", "canned"):
        return {"text": fallback, "by": "template", "why": got.get("error", "no model available")}
    extra = _numbers(got["text"]) - _numbers(facts) - {"1", "2", "3"}
    if extra:
        return {"text": fallback, "by": "template", "why": f"model draft discarded: it added numbers {sorted(extra)}"}
    return {"text": got["text"].strip(), "by": "model", "tier": got["tier"]}
