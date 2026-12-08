"""A model drafts a detection; the gate decides. One repair round, then a labelled template."""

import json

from . import data, engine, model

SYSTEM = ('Write one security detection as JSON only, no prose. Shape: {"title":"...","where":[{"field":"action","op":"eq","value":"..."}],'
          '"group_by":"actor","count_gte":1,"window_min":10,"severity":"high","runbook":["step one","step two"]}. '
          "ops: eq, neq, in, not_in, gte. Use only the listed fields and values. Never match a specific actor name.")

TEMPLATES = {
    "T1562.008": [("action", "in", ["StopLogging", "DeleteTrail"])],
    "T1098.001": [("action", "eq", "CreateAccessKey"), ("resource", "eq", "other-user")],
    "T1621": [("action", "eq", "mfa.push"), ("outcome", "eq", "denied")],
    "T1078.004": [("action", "eq", "session.start"), ("country", "not_in", ["US", "GB", "IN"])],
    "T1537": [("action", "eq", "storage.copy"), ("resource", "eq", "external"), ("bytes", "gte", 1_000_000_000)],
    "T1552.007": [("action", "eq", "list"), ("target", "eq", "secrets"), ("resource", "eq", "all-namespaces")],
    "T1611": [("action", "eq", "create"), ("target", "eq", "pods"), ("resource", "eq", "privileged")],
    "T1059.004": [("process", "eq", "bash-reverse"), ("resource", "eq", "ci-runner")],
    "T1555.003": [("target", "eq", "browser-credentials"), ("process", "eq", "unsigned")],
    "T1098.003": [("action", "eq", "roleAssignment.write"), ("target", "eq", "Owner"), ("resource", "neq", "pipeline")],
    "T1195.002": [("action", "eq", "workflow.push"), ("target", "eq", "outbound-secret-step")],
    "T1657": [("action", "eq", "sign.request"), ("target", "eq", "unlisted")],
}
OWNERS = {"identity": "identity-detection", "cloud": "cloud-detection", "endpoint": "endpoint-detection", "infrastructure": "platform-detection"}


def assemble(technique_id: str, body: dict) -> dict:
    """Code owns identity, source, owner and schedule; the model only supplies the logic and wording."""
    t = data.BY_ID[technique_id]
    count = body.get("count_gte", 1)
    return {"id": f"{t['source'].replace('_', '-')}-{technique_id.lower().replace('.', '-')}", "title": str(body.get("title") or t["name"])[:90],
            "technique": technique_id, "source": t["source"], "severity": body.get("severity", "high"),
            "owner": OWNERS[data.SOURCES[t["source"]][1]], "schedule_min": 5, "where": body.get("where"),
            "group_by": body.get("group_by", "actor"), "count_gte": 5 if technique_id == "T1621" and count == 1 else count,
            "window_min": body.get("window_min", 10), "runbook": body.get("runbook")}


def template(technique_id: str) -> dict:
    where = [{"field": f, "op": o, "value": v} for f, o, v in TEMPLATES[technique_id]]
    return assemble(technique_id, {"where": where, "runbook": ["Confirm the actor and what changed", "Contain the account or workload"]})


def prompt_for(technique_id: str) -> str:
    t = data.BY_ID[technique_id]
    return f"Threat: {t['name']}. {t['story']}\nFields: {', '.join(data.SOURCES[t['source']][7])}\nKnown values: {t['values']}"


def parse(text: str) -> dict | None:
    start, end = text.find("{"), text.rfind("}")
    try:
        body = json.loads(text[start:end + 1])
    except ValueError:
        return None
    return body if isinstance(body, dict) else None


def draft(technique_id: str, statuses: dict, use_model: bool, visitor: str = "") -> dict:
    attempts = []
    prompt = prompt_for(technique_id)
    if use_model and statuses[data.BY_ID[technique_id]["source"]] == "ready":
        for round_no in (1, 2):
            reply = model.chat(SYSTEM, prompt, 260, visitor)
            if not reply or "text" not in reply:
                attempts.append({"round": round_no, "error": (reply or {}).get("error", "no model configured"), "passed": False})
                break
            who = {"tier": reply["tier"], "model": reply["model"], "label": reply["label"]}
            body = None if reply["tier"] == "offline" else parse(reply["text"])
            if body is None:
                attempts.append({"round": round_no, "error": "reply was not a JSON rule", "passed": False, "reply": reply["text"][:300], **who})
                break
            rule = assemble(technique_id, body)
            result = engine.gate(rule, statuses)
            failed = [f"{c['name']}: {c['detail']}" for c in result["checks"] if not c["ok"]]
            attempts.append({"round": round_no, "passed": result["passed"], "failed": failed, **who})
            if result["passed"]:
                return {"origin": "model", "rule": rule, "gate": result, "attempts": attempts}
            prompt = f"{prompt_for(technique_id)}\nYour last rule failed: {' | '.join(failed)[:300]}\nLast rule: {json.dumps(body.get('where'))[:300]}"
    rule = template(technique_id)
    return {"origin": "template", "rule": rule, "gate": engine.gate(rule, statuses), "attempts": attempts}
