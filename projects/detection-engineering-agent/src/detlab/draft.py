"""Draft a detection from a threat description: model first, rule-based template as the labelled fallback."""

import re

from detlab import model, rules
from detlab.telemetry import THREATS

TEMPLATES = {
    "credential_stuffing": {"source": "auth", "where": [{"field": "outcome", "op": "eq", "value": "failure"},
                                                         {"field": "action", "op": "eq", "value": "login"}],
                            "group_by": "ip", "window_s": 300, "min_count": 5},
    "service_key_exfil": {"source": "api_gw", "where": [{"field": "role", "op": "eq", "value": "service_role"}],
                          "group_by": "ip", "window_s": 600, "min_count": 10},
    "iam_priv_esc": {"source": "cloudtrail", "where": [{"field": "action", "op": "in",
                                                         "value": ["AttachUserPolicy", "CreateAccessKey", "PutUserPolicy"]}],
                     "group_by": "actor", "window_s": 3600, "min_count": 1},
    "k8s_secret_theft": {"source": "k8s_audit", "where": [{"field": "action", "op": "in", "value": ["exec", "secrets/get"]}],
                         "group_by": "actor", "window_s": 600, "min_count": 3},
    "signup_abuse": {"source": "auth", "where": [{"field": "action", "op": "eq", "value": "signup"}],
                     "group_by": "ip", "window_s": 600, "min_count": 10},
    "pg_copy_exfil": {"source": "pg_audit", "where": [{"field": "action", "op": "in",
                                                        "value": ["copy_to_program", "copy_to_stdout"]}],
                      "group_by": "actor", "window_s": 3600, "min_count": 1},
}

SYSTEM = "You write one detection rule as compact JSON for a SQL event store. Reply with the JSON object only."
EXAMPLE = ('{"source":"api_gw","where":[{"field":"role","op":"eq","value":"anon"},'
           '{"field":"action","op":"eq","value":"rest_delete"}],"group_by":"ip","window_s":300,"min_count":20}')


def prompt_for(text: str) -> str:
    return ("Sources: auth, api_gw, cloudtrail, k8s_audit, pg_audit. Fields: actor, ip, asn, tenant, action, outcome, "
            "bytes, role, target. Operators: eq, ne, in, not_in, gte, lte. Actions: login, signup, rest_select, "
            "AttachUserPolicy, CreateAccessKey, PutUserPolicy, exec, secrets/get, copy_to_program, copy_to_stdout.\n"
            f"Example, threat 'an anonymous client deleting many rows': {EXAMPLE}\n"
            f"Threat: {text}\nRule:")


def match_threat(text: str) -> str | None:
    words = set(re.findall(r"[a-z_\-]+", text.lower()))
    best, score = None, 0
    for tid, t in THREATS.items():
        s = sum(1 for k in t["keywords"] if k in words or any(k in w for w in words))
        if s > score:
            best, score = tid, s
    return best


def rule_based(threat_id: str) -> dict:
    return rules.normalise(TEMPLATES[threat_id])


def draft(threat_id: str | None, text: str, use_model: bool, visitor: str = "") -> dict:
    tid = threat_id if threat_id in THREATS else match_threat(text)
    if tid is None:
        return {"error": "no known threat matches that description; pick one of the listed threats"}
    text = text.strip() or THREATS[tid]["text"]
    out = {"threat": tid, "threat_text": text, "answer_source": "rules", "tier": "none", "rejected": []}
    if use_model:
        res = model.chat(SYSTEM, prompt_for(text), 150, visitor)
        if res is None:
            out["tier"] = "unconfigured"
        elif res.get("tier") == "error":
            out["tier"], out["model_error"] = "error", res["error"]
        else:
            out.update(tier=res["tier"], model=res["model"], label=res["label"], model_text=res["text"])
            if res["tier"] == "offline":
                out["rule"] = rule_based(tid)
                out["sql"] = rules.show_sql(out["rule"])
                out["violations"] = []
                return out
            cand = rules.parse(res["text"])
            problems = rules.validate(cand) if cand is not None else ["the reply contained no JSON object"]
            if cand is not None and not problems and cand["source"] != THREATS[tid]["source"]:
                problems = [f"source {cand['source']!r} does not carry the telemetry for this threat "
                            f"({THREATS[tid]['source']})"]
            if not problems:
                out["answer_source"], out["rule"] = "model", rules.normalise(cand)
            else:
                out["rejected"] = problems
    if "rule" not in out:
        out["rule"] = rule_based(tid)
    out["sql"] = rules.show_sql(out["rule"])
    out["violations"] = rules.validate(out["rule"])
    return out


