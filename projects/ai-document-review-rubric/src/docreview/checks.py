"""Deterministic rubric checks. Each returns findings; none calls a model."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .data import NUM_WORDS, VAGUE

WORD_NUM = {v: k for k, v in NUM_WORDS.items()}
REQUIRED = {
    "design_doc": ["alternatives", "risks"],
    "api_spec": ["authentication", "errors"],
    "migration_plan": ["rollback", "validation"],
    "runbook": ["verification", "escalation"],
}
DIMENSION = {
    "count_mismatch": "accuracy", "duration_mismatch": "accuracy",
    "undefined_reference": "accuracy", "endpoint_mismatch": "accuracy",
    "bad_status_code": "accuracy", "slo_mismatch": "accuracy", "false_claim": "accuracy",
    "missing_section": "completeness",
    "vague_language": "clarity", "run_on_sentence": "clarity",
}
FIX = {
    "count_mismatch": "Make the stated count match the listed items.",
    "duration_mismatch": "Recompute the total from the per-phase figures.",
    "undefined_reference": "Point the reference at something that exists, or add it.",
    "endpoint_mismatch": "List exactly the endpoints that are specified below.",
    "bad_status_code": "Use 204 or 200 for DELETE and 200 for GET; reserve 201 for creation.",
    "slo_mismatch": "Use one latency figure everywhere, or explain why they differ.",
    "false_claim": "Remove the claim or replace it with a sourced, correct statement.",
    "missing_section": "Add the missing section.",
    "vague_language": "Replace vague phrases with a number, an owner or a condition.",
    "run_on_sentence": "Split the sentence so each one carries one idea.",
}
# Known-wrong statements only. Anything not listed here is missed on purpose: a
# lexicon cannot know every false claim, and the eval reports that gap.
FALSE_CLAIM_PATTERNS = [
    r"kafka guarantees global ordering", r"uuid v4 values are sortable",
    r"put is not idempotent", r"logical replication copies sequences automatically",
    r"dns changes propagate instantly", r"restarting a pod always clears",
]
# Items listed on a line of their own: "- Phase N:" in plans, "N." in runbooks.
ITEM = {"phases": re.compile(r"^- Phase \d+", re.M), "steps": re.compile(r"^\d+\. ", re.M)}


@dataclass
class Finding:
    check: str
    dimension: str
    severity: str
    line: int
    message: str
    fix: str
    id: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _line_of(text: str, needle: str) -> int:
    idx = text.lower().find(needle.lower())
    return text.count("\n", 0, idx) + 1 if idx >= 0 else 1


def _f(check: str, line: int, message: str, severity: str = "major") -> Finding:
    return Finding(check, DIMENSION[check], severity, line, message, FIX[check])


def headings(text: str) -> list[str]:
    return [h.strip().lower() for h in re.findall(r"^#{2,3} (.+)$", text, re.M)]


def check_count_mismatch(text, slice_, params):
    m = re.search(r"(?:in|has) (\w+) (phases|steps)\b", text)
    if not m:
        return []
    stated = WORD_NUM.get(m.group(1).lower()) or (int(m.group(1)) if m.group(1).isdigit() else None)
    actual = len(ITEM[m.group(2)].findall(text))
    if stated is None or stated == actual:
        return []
    return [_f("count_mismatch", _line_of(text, m.group(0)),
               f"States {stated} {m.group(2)} but lists {actual}.")]


def check_duration_mismatch(text, slice_, params):
    m = re.search(r"total downtime of (\d+) minutes", text)
    if not m:
        return []
    parts = [int(x) for x in re.findall(r"\(downtime: (\d+) min\)", text)]
    if int(m.group(1)) == sum(parts):
        return []
    return [_f("duration_mismatch", _line_of(text, m.group(0)),
               f"States {m.group(1)} minutes of downtime; the phases add up to {sum(parts)}.")]


def check_undefined_reference(text, slice_, params):
    out = []
    unit = "phases" if slice_ == "migration_plan" else "steps"
    count = len(ITEM[unit].findall(text))
    for m in re.finditer(r"(?:see|go back to|repeat) (phase|step) (\d+)", text, re.I):
        if int(m.group(2)) > count:
            out.append(_f("undefined_reference", _line_of(text, m.group(0)),
                          f"Refers to {m.group(1)} {m.group(2)}; only {count} exist."))
            break
    have = headings(text)
    for m in re.finditer(r'see section "([^"]+)"', text):
        if m.group(1).lower() not in have:
            out.append(_f("undefined_reference", _line_of(text, m.group(0)),
                          f'Refers to section "{m.group(1)}", which does not exist.'))
    return out


def check_endpoint_mismatch(text, slice_, params):
    m = re.search(r"^Endpoints: (.+)$", text, re.M)
    if not m:
        return []
    listed = {e.strip() for e in m.group(1).split(",")}
    defined = set(re.findall(r"^### (.+)$", text, re.M))
    if listed == defined:
        return []
    diff = sorted(listed ^ defined)
    return [_f("endpoint_mismatch", _line_of(text, "Endpoints:"),
               "Overview and endpoint sections disagree on: " + ", ".join(diff) + ".")]


def check_bad_status_code(text, slice_, params):
    out = []
    for m in re.finditer(r"^### (GET|DELETE) (.+)\nReturns: 201", text, re.M):
        out.append(_f("bad_status_code", _line_of(text, m.group(0)),
                      f"{m.group(1)} {m.group(2)} returns 201, which signals creation."))
    return out


def check_slo_mismatch(text, slice_, params):
    vals = re.findall(r"p99[^0-9\n]{0,40}(\d+)ms", text)
    if len(set(vals)) <= 1:
        return []
    return [_f("slo_mismatch", _line_of(text, "p99"),
               "p99 latency is stated as " + " and ".join(sorted(set(vals), key=int)) + " ms.")]


def check_missing_section(text, slice_, params):
    have = headings(text)
    return [_f("missing_section", 1, f'No "{req.title()}" section.')
            for req in REQUIRED.get(slice_, []) if req not in have]


def vague_density(text: str) -> float:
    words = max(len(text.split()), 1)
    low = text.lower()
    return 100 * sum(low.count(p) for p in VAGUE) / words


def check_vague_language(text, slice_, params):
    d = vague_density(text)
    if d <= params["vague_density"]:
        return []
    return [_f("vague_language", 1, f"{d:.1f} vague phrases per 100 words.", "minor")]


def check_run_on_sentence(text, slice_, params):
    out = []
    for s in re.split(r"(?<=[.!?])\s+|\n", text.replace("etc.", "etc")):
        n = len(s.split())
        if n > params["max_sentence_words"]:
            out.append(_f("run_on_sentence", _line_of(text, s[:30]),
                          f"A sentence of {n} words.", "minor"))
    return out


def check_false_claim(text, slice_, params):
    low = text.lower()
    return [_f("false_claim", _line_of(text, m.group(0)), f'Known-wrong claim: "{m.group(0)}".')
            for p in FALSE_CLAIM_PATTERNS if (m := re.search(p, low))]


CHECKS = {
    "count_mismatch": check_count_mismatch, "duration_mismatch": check_duration_mismatch,
    "undefined_reference": check_undefined_reference, "endpoint_mismatch": check_endpoint_mismatch,
    "bad_status_code": check_bad_status_code, "slo_mismatch": check_slo_mismatch,
    "missing_section": check_missing_section, "vague_language": check_vague_language,
    "run_on_sentence": check_run_on_sentence, "false_claim": check_false_claim,
}


def run_checks(text: str, slice_: str, config: dict) -> list[Finding]:
    findings: list[Finding] = []
    for name, fn in CHECKS.items():
        if name in config["off"] or slice_ in config.get("off_slices", {}).get(name, ()):
            continue
        findings += fn(text, slice_, config)
    for k, f in enumerate(findings, 1):
        f.id = f"F{k}"
    return findings


def scores(findings: list[Finding]) -> dict[str, int]:
    pen = {"major": 2, "minor": 1}
    out = {"accuracy": 5, "completeness": 5, "clarity": 5}
    for f in findings:
        out[f.dimension] = max(1, out[f.dimension] - pen[f.severity])
    return out
