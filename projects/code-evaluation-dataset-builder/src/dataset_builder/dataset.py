"""Dataset records, their JSON schema, JSONL export and the quality metrics."""

import hashlib
import json

import jsonschema

from dataset_builder.grader import PATTERNS

RECORD_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "code-evaluation record",
    "type": "object",
    "additionalProperties": False,
    "required": ["id", "task_id", "family", "prompt", "function", "attempt", "attempt_source",
                 "verdict", "correction", "rationale", "seed"],
    "properties": {
        "id": {"type": "string", "pattern": "^[0-9a-f]{12}$"},
        "task_id": {"type": "string", "minLength": 1},
        "family": {"type": "string"},
        "prompt": {"type": "string", "minLength": 1},
        "function": {"type": "string"},
        "attempt": {"type": "string", "minLength": 1},
        "attempt_source": {
            "type": "object", "additionalProperties": False, "required": ["kind", "name"],
            "properties": {"kind": {"enum": ["scripted", "llm", "author"]}, "name": {"type": "string"},
                           "tier": {"type": ["string", "null"]}},
        },
        "verdict": {
            "type": "object", "additionalProperties": False,
            "required": ["pattern", "detail", "naive_pass", "hardened_pass", "visible", "hidden"],
            "properties": {
                "pattern": {"enum": list(PATTERNS)},
                "detail": {"type": "string"},
                "naive_pass": {"type": "boolean"},
                "hardened_pass": {"type": "boolean"},
                "visible": {"type": "object"},
                "hidden": {"type": "object"},
                "failing_case": {"type": ["object", "null"]},
                "flags": {"type": "array", "items": {"type": "string"}},
            },
        },
        "correction": {
            "type": "object", "additionalProperties": False, "required": ["code", "verified", "diff"],
            "properties": {"code": {"type": "string"}, "verified": {"type": "boolean"},
                           "diff": {"type": "string"}},
        },
        "rationale": {
            "type": "object", "additionalProperties": False, "required": ["text", "source"],
            "properties": {"text": {"type": "string", "minLength": 1}, "source": {"enum": ["template", "llm"]}},
        },
        "seed": {"type": "integer"},
    },
}

TEMPLATES = {
    "pass": "The attempt passes the visible examples and all hidden checks; keep it as a positive example.",
    "syntax_error": "The code does not parse ({detail}); the model did not produce runnable Python.",
    "forbidden_construct": "The code reaches outside the allowed sandbox surface: {detail}.",
    "load_error": "The module fails while loading: {detail}.",
    "runtime_error": "The code raises on a valid input: {detail}.",
    "timeout": "The logic is right on small inputs but too slow at scale: {detail}.",
    "wrong_answer": "The visible example is already wrong: {detail}.",
    "edge_case_miss": "Visible examples pass, a hidden edge case does not: {detail}.",
    "hardcoded_outputs": "The code gets its visible passes by returning remembered outputs, not by solving "
                         "the task: {detail}.",
}


def template_rationale(pattern: str, detail: str) -> str:
    return TEMPLATES[pattern].format(detail=detail or "see failing case")


def make_record(task, code: str, source: dict, verdict: dict, corr: dict, rationale: dict) -> dict:
    digest = hashlib.sha256(json.dumps([task.id, code, verdict["seed"]]).encode()).hexdigest()[:12]
    v = {k: verdict[k] for k in ("pattern", "detail", "naive_pass", "hardened_pass", "visible", "hidden",
                                 "failing_case", "flags")}
    return {"id": digest, "task_id": task.id, "family": task.family, "prompt": task.prompt,
            "function": task.fn, "attempt": code, "attempt_source": source, "verdict": v,
            "correction": corr, "rationale": rationale, "seed": verdict["seed"]}


def validate(record: dict) -> list[str]:
    v = jsonschema.Draft202012Validator(RECORD_SCHEMA)
    return [f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in v.iter_errors(record)]


def to_jsonl(records: list[dict]) -> str:
    bad = [(r.get("id"), validate(r)) for r in records if validate(r)]
    if bad:
        raise ValueError(f"records fail the schema: {bad[:3]}")
    return "".join(json.dumps(r, sort_keys=True) + "\n" for r in records)


def quality(rows: list[dict]) -> dict:
    """rows: one {task_id, family, profile, pattern, naive_pass, hardened_pass} per graded attempt."""
    def rate(sel, key):
        return round(sum(r[key] for r in sel) / len(sel), 3) if sel else 0.0

    by_family, by_profile, by_task = {}, {}, {}
    for fam in sorted({r["family"] for r in rows}):
        sel = [r for r in rows if r["family"] == fam]
        by_family[fam] = {"attempts": len(sel), "naive": rate(sel, "naive_pass"),
                          "hardened": rate(sel, "hardened_pass")}
    for prof in sorted({r["profile"] for r in rows}):
        sel = [r for r in rows if r["profile"] == prof]
        by_profile[prof] = {"attempts": len(sel), "naive": rate(sel, "naive_pass"),
                            "hardened": rate(sel, "hardened_pass")}
    for tid in dict.fromkeys(r["task_id"] for r in rows):
        sel = [r for r in rows if r["task_id"] == tid]
        h = rate(sel, "hardened_pass")
        by_task[tid] = {"hardened": h, "naive": rate(sel, "naive_pass"),
                        "discriminates": 0.0 < h < 1.0,
                        "patterns": sorted({r["pattern"] for r in sel if r["pattern"] != "pass"})}
    patterns: dict[str, int] = {}
    for r in rows:
        patterns[r["pattern"]] = patterns.get(r["pattern"], 0) + 1
    overall_naive, overall_hard = rate(rows, "naive_pass"), rate(rows, "hardened_pass")
    return {"by_family": by_family, "by_profile": by_profile, "by_task": by_task,
            "patterns": dict(sorted(patterns.items())),
            "overall": {"attempts": len(rows), "naive": overall_naive, "hardened": overall_hard,
                        "inflation": round(overall_naive - overall_hard, 3),
                        "discriminating_tasks": sum(t["discriminates"] for t in by_task.values()),
                        "tasks": len(by_task)}}
