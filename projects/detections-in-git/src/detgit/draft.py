"""A model drafts a rule for a coverage gap. The tests are written by people, not by the model,
and the draft goes through the same CI as any other pull request."""

import json

from . import engine, gateway, pipeline


def _dns(queries, label_len):
    return [{"class": "dns_activity", "src_ip": "10.9.0.4", "query": f"{i:02d}{'a' * label_len}.example.test", "query_len": label_len + 2} for i in range(queries)]


def _smb(port, sent, ip="10.20.0.44"):
    return [{"class": "network_activity", "src_ip": ip, "dst_port": port, "bytes_out": sent}]


GAPS = {
    "T1071.004": {
        "id": "dns_tunnel",
        "title": "DNS tunnelling: many long, unique names from one host",
        "severity": "high",
        "event_class": "dns_activity",
        "ask": "One host sends at least 8 different DNS queries within an hour whose first label (field query_len) is longer than 30 characters.",
        "template": {"where": [{"field": "query_len", "op": "gt", "value": 30}], "group_by": "src_ip", "min_count": 8, "window_min": 60, "distinct_field": "query"},
        "tests": [
            {"name": "twelve long unique names fire", "expect": True, "events": _dns(12, 40)},
            {"name": "twelve short names are quiet", "expect": False, "events": _dns(12, 8)},
            {"name": "two long CDN names are quiet", "expect": False, "events": _dns(2, 40)},
        ],
        "playbook": [{"step": "Sinkhole the parent domain", "approval": True}, {"step": "List other hosts that queried it", "approval": False}, {"step": "Isolate the source host", "approval": True}],
    },
    "T1021.002": {
        "id": "smb_from_workstation",
        "title": "Large SMB transfer from a workstation",
        "severity": "high",
        "event_class": "network_activity",
        "ask": "A workstation (field asset_tier equals workstation) sends more than 1000000 bytes (field bytes_out) to destination port 445 (field dst_port).",
        "template": {
            "where": [{"field": "dst_port", "op": "eq", "value": 445}, {"field": "asset_tier", "op": "eq", "value": "workstation"}, {"field": "bytes_out", "op": "gt", "value": 1000000}],
            "group_by": "src_ip",
            "min_count": 1,
            "window_min": 60,
        },
        "tests": [
            {"name": "40 MB from a workstation over SMB fires", "expect": True, "events": _smb(445, 40_000_000)},
            {"name": "a server backup job is quiet", "expect": False, "events": _smb(445, 40_000_000, "10.20.1.9")},
            {"name": "a small file share read is quiet", "expect": False, "events": _smb(445, 4000)},
        ],
        "playbook": [{"step": "Isolate the workstation", "approval": True}, {"step": "Check the destination server for new services", "approval": False}],
    },
}

SYSTEM = (
    "You write SIEM detection rules as JSON only. Keys: where (list of {field, op, value}), group_by, min_count, window_min, distinct_field (optional). "
    "Operators: eq, ne, contains, gt. group_by is one of id, user, host, src_ip. Use only the listed fields. window_min is in minutes (one hour is 60). "
    "Write one where condition for every requirement in the request. No prose."
)


def _build(technique: str, body: dict) -> dict:
    g = GAPS[technique]
    rule = {k: g[k] for k in ("id", "title", "severity", "event_class")}
    rule["technique"] = technique
    rule.update({k: body[k] for k in ("where", "group_by", "min_count", "window_min", "distinct_field") if body.get(k) is not None})
    rule["playbook"] = g["playbook"]
    rule["tests"] = g["tests"]
    return rule


def draft(technique: str, before: dict, use_model: bool = True, visitor: str = "") -> dict:
    g = GAPS[technique]
    rejected, why = None, "model not asked"
    if use_model:
        prompt = f"Fields: {', '.join(engine.FIELDS)}\nEvent class: {pipeline.CLASS_NAMES[g['event_class']]}\nDetect: {g['ask']}\nExample: " + json.dumps(
            {"where": [{"field": "dst_port", "op": "eq", "value": 22}], "group_by": "src_ip", "min_count": 5, "window_min": 10}
        )
        answer = gateway.chat(SYSTEM, prompt, max_tokens=200, visitor=visitor)
        body = gateway.json_obj(answer["text"]) if answer else None
        why = "the model did not answer in time" if not answer else "the model answer was not a rule"
        if body and "where" in body:
            rule = _build(technique, body)
            try:
                res = engine.ci(rule, g["tests"], before, noise_must_fall=False)
            except (TypeError, ValueError, KeyError, OverflowError):
                res = {"pass": False, "checks": [{"check": "Rule matches the schema", "ok": False, "detail": "the rule could not be run"}]}
            by = f"model ({answer['label']}, tier {answer['tier']})"
            if res["pass"]:
                return _result(rule, res, by, None, "")
            rejected, why = {"by": by, "rule": body, "checks": res["checks"]}, "the model draft failed CI"
    rule = _build(technique, g["template"])
    return _result(rule, engine.ci(rule, g["tests"], before, noise_must_fall=False), "rule template", rejected, why)


def _result(rule, res, source, rejected, why):
    sql, params = engine.compile_sql(rule)
    return {"rule": rule, "ci": res, "source": source, "rejected": rejected, "why": why, "sql": sql, "params": params}
