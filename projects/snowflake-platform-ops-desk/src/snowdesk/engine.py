"""Run loop: deterministic checks decide, the model only orders and explains."""

from __future__ import annotations

import re

from . import domain, llm


def parse(text: str) -> dict:
    out = {"plan": "", "note": ""}
    key = ""
    for line in text.replace("**", "").splitlines():
        m = re.match(r"\s*(PLAN|NOTE)\s*:\s*(.*)", line, re.IGNORECASE)
        if m:
            key = m.group(1).lower()
            out[key] = m.group(2)
        elif key:
            out[key] += " " + line.strip()
    return {k: v.strip() for k, v in out.items()}


DONE_CLAIM = re.compile(
    r"\b(has|have|had)\s+(\w+\s+)?been\b|\b(was|were)\s+(backfilled|fixed|repaired|corrected|restored)\b"
    r"|\bnow\s+(is\s+)?(correct|right|fixed|clean|available)\b|\b(we|i)(\s+have|'ve)\b", re.IGNORECASE)


def code_note(kind: str, findings: list[dict]) -> str:
    lead = {"account": "Not changed yet. To fix",
            "replication": "Not repaired yet. Still to repair",
            "pr": "To the author: please change these before merging"}[kind]
    return f"{lead}: " + "; ".join(dict.fromkeys(f["why"] for f in findings)) + "."


def validate_plan(plan: str, found: set[str]) -> tuple[list[str], list[str]]:
    """Split the model's proposed finding codes into accepted (real findings) and rejected."""
    accepted, rejected = [], []
    for t in (t for t in re.split(r"[\s,;]+", plan.strip()) if t):
        t = t.strip("`'\".").lower()
        if t in found and t not in accepted:
            accepted.append(t)
        elif t not in found and t not in rejected:
            rejected.append(t)
    return accepted, rejected


def run(kind: str, artifact: str, visitor: str = "") -> dict:
    before = domain.check(kind, artifact)
    found = {f["code"] for f in before}
    result = {"kind": kind, "findings": before, "ai": {"available": False}, "rejected": [],
              "applied": [], "fallback": False, "sql": ""}
    if not before:
        result.update(after=[], fixed=artifact)
        return result
    if "unparseable" in found:
        result.update(after=before, fixed=artifact)
        return result
    try:
        reply = llm.chat(domain.SYSTEMS[kind], domain.prompt(before), visitor=visitor,
                         max_tokens=domain.MAX_TOKENS)
        parsed = parse(reply["text"])
        accepted, rejected = validate_plan(parsed["plan"], found)
        result["ai"] = {"available": True, "tier": reply["tier"], "model": reply["model"],
                        "label": reply["label"], "plan": parsed["plan"], "note": parsed["note"],
                        "note_source": "model"}
        # The small fallback model claims work was done and parrots its instructions.
        if reply["tier"] == "fallback" or not parsed["note"] or DONE_CLAIM.search(parsed["note"]):
            result["ai"].update(note=code_note(kind, before), note_source="code")
        result["rejected"] = rejected
    except llm.GatewayUnavailable as exc:
        accepted = []
        result["ai"] = {"available": False, "reason": str(exc)[:160]}
    order = list(accepted)
    fixed = artifact
    for code in accepted:
        fixed = domain.apply_fix(kind, fixed, code)
    after = domain.check(kind, fixed)
    if after:
        # What the model skipped or got wrong is repaired in rule-table order, and labelled so.
        result["fallback"] = True
        for f in after:
            order.append(f["code"])
            fixed = domain.apply_fix(kind, fixed, f["code"])
        after = domain.check(kind, fixed)
    result.update(applied=accepted, after=after, fixed=fixed,
                  sql=domain.render_sql(kind, artifact, order))
    return result


def evaluate() -> dict:
    classes = sorted({domain.base(c) for s in domain.SCENARIOS for c in s["expect"]})
    rows = []
    for c in classes:
        tp = fp = fn = 0
        for s in domain.SCENARIOS:
            got = {domain.base(f["code"]) for f in domain.check(s["kind"], s["artifact"])}
            exp = {domain.base(x) for x in s["expect"]}
            tp += (c in got) and (c in exp)
            fp += (c in got) and (c not in exp)
            fn += (c not in got) and (c in exp)
        rows.append({"class": c, "tp": tp, "fp": fp, "fn": fn,
                     "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
                     "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0})
    repaired = exact = 0
    for s in domain.SCENARIOS:
        fixed = s["artifact"]
        found = domain.check(s["kind"], fixed)
        exact += {f["code"] for f in found} == set(s["expect"])
        for f in found:
            fixed = domain.apply_fix(s["kind"], fixed, f["code"])
        repaired += not domain.check(s["kind"], fixed)
    n = len(domain.SCENARIOS)
    return {"scenarios": n, "exact_match": exact, "classes": rows, "repaired_clean": repaired,
            "gate": "pass" if exact == n and repaired == n else "fail"}
