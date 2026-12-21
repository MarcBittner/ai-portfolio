"""Shared run loop: deterministic checks decide, the model only orders and explains."""

from __future__ import annotations

import re

from . import domain, llm, loader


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


def validate_plan(plan: str, found: set[str]) -> tuple[list[str], list[str]]:
    """Split the model's proposed fix ids into accepted (real findings) and rejected."""
    ids = [t for t in re.split(r"[\s,;]+", plan.strip()) if t]
    accepted, rejected = [], []
    for t in ids:
        t = t.strip("`'\".").lower()
        if t in found and t not in accepted:
            accepted.append(t)
        elif t not in found and t not in rejected:
            rejected.append(t)
    return accepted, rejected


def run(scn: dict, artifact: str, visitor: str = "") -> dict:
    before = domain.check(artifact)
    found = {f["code"] for f in before}
    result = {"findings": before, "ai": {"available": False}, "rejected": [], "applied": [],
              "fallback": False}
    if not before:
        result["after"] = []
        result["fixed"] = artifact
        result["load"] = {"before": loader.run(artifact), "after": loader.run(artifact)}
        return result
    try:
        reply = llm.chat(domain.SYSTEM, domain.prompt(artifact, before), visitor=visitor,
                         max_tokens=domain.MAX_TOKENS)
        parsed = parse(reply["text"])
        accepted, rejected = validate_plan(parsed["plan"], found)
        result["ai"] = {"available": True, "tier": reply["tier"], "model": reply["model"],
                        "label": reply["label"], "plan": parsed["plan"], "note": parsed["note"]}
        result["rejected"] = rejected
    except llm.GatewayUnavailable as exc:
        accepted = []
        result["ai"] = {"available": False, "reason": str(exc)[:160]}
    fixed = artifact
    for code in accepted:
        fixed = domain.apply_fix(fixed, code)
    after = domain.check(fixed)
    if after:
        # Anything the model skipped or got wrong is repaired by the rule table, and labelled so.
        result["fallback"] = True
        for f in after:
            fixed = domain.apply_fix(fixed, f["code"])
        after = domain.check(fixed)
    result.update(applied=accepted, after=after, fixed=fixed)
    result["load"] = {"before": loader.run(artifact), "after": loader.run(fixed)}
    return result


def evaluate() -> dict:
    classes = sorted({c for s in domain.SCENARIOS for c in s["expect"]})
    rows = []
    for c in classes:
        tp = fp = fn = 0
        for s in domain.SCENARIOS:
            got = {f["code"] for f in domain.check(s["artifact"])}
            exp = set(s["expect"])
            tp += (c in got) and (c in exp)
            fp += (c in got) and (c not in exp)
            fn += (c not in got) and (c in exp)
        rows.append({"class": c, "tp": tp, "fp": fp, "fn": fn,
                     "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
                     "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0})
    repaired = 0
    for s in domain.SCENARIOS:
        fixed = s["artifact"]
        for f in domain.check(fixed):
            fixed = domain.apply_fix(fixed, f["code"])
        repaired += not domain.check(fixed)
    converged = sum(loader.run(_repaired(s["artifact"]))["snapshot"] == _REFERENCE for s in domain.SCENARIOS)
    exact = sum({f["code"] for f in domain.check(s["artifact"])} == set(s["expect"])
                for s in domain.SCENARIOS)
    return {"scenarios": len(domain.SCENARIOS), "exact_match": exact, "classes": rows,
            "repaired_clean": repaired, "loads_converge": converged,
            "gate": "pass" if exact == len(domain.SCENARIOS)
            and repaired == len(domain.SCENARIOS)
            and converged == len(domain.SCENARIOS) else "fail"}


def _repaired(artifact: str) -> str:
    for f in domain.check(artifact):
        artifact = domain.apply_fix(artifact, f["code"])
    return artifact


_REFERENCE = loader.run(domain.GOOD)["snapshot"]
