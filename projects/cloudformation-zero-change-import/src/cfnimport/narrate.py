"""The model writes the pull request description; the code rejects it if it disagrees with the plan."""

from __future__ import annotations

import re

from . import llm

SYSTEM = ("You write pull request descriptions for infrastructure changes. Reply with two short plain sentences: what this moves into Terraform, "
          "then what the reviewer must watch. Use only the facts given.")


def facts(p: dict) -> str:
    lines = [p["summary"], p["headline"]]
    for r in p["resources"]:
        for d in r["diffs"][:2]:
            lines.append(f"- {r['address']}: {d['attr']} differs" + (" and forces a replacement" if d["replaces"] else ""))
    lines += [f"- follow up later: {f}" for f in p["followups"][:2]]
    lines += [f"- stays in CloudFormation: {u['logical_id']}" for u in p["unsupported"]]
    if p["state"] == "ready":
        lines.append("- imports: " + ", ".join(r["address"] for r in p["resources"][:6]))
    return "\n".join(lines[:12])


def template(p: dict) -> str:
    text = f"Moves {len(p['resources'])} resources from CloudFormation into Terraform. {p['summary']} {p['headline']}"
    bad = [r["address"] for r in p["resources"] if r["action"] == "replace"]
    if bad:
        text += f" Do not apply: {', '.join(bad)} would be destroyed and recreated."
    if p["followups"]:
        text += f" Follow up separately: {p['followups'][0]}."
    return text


def problem_with(text: str, p: dict) -> str:
    known = {r["address"] for r in p["resources"]}
    for ref in re.findall(r"\baws_[a-z0-9_]+\.[a-z0-9_]+", text):
        if ref not in known:
            return f"it named {ref}, which is not in the plan"
    if p["state"] != "ready" and re.search(r"\b(zero|no) changes\b|\bsafe to (apply|import|merge)\b|\bnothing (will )?change", text, re.I):
        return "it called a plan with changes safe"
    counts = {"destroy": sum(r["action"] == "replace" for r in p["resources"]), "change": sum(r["action"] == "update" for r in p["resources"])}
    for n, verb in re.findall(r"\b(\d+) to (change|destroy)\b", text):
        if int(n) != counts[verb]:
            return f"it said {n} to {verb}; the plan says {counts[verb]}"
    return ""


def whole_sentences(text: str) -> str:
    text = text.strip()
    cut = max(text.rfind(". "), len(text) - 1 if text.endswith(".") else -1)
    return text[: cut + 1] if cut > 0 else text


def note(p: dict, visitor: str = "") -> dict:
    try:
        a = llm.chat(SYSTEM, facts(p), visitor=visitor, max_tokens=70, timeout=110)
    except llm.LLMUnavailable as exc:
        return {"text": template(p), "source": f"written by code (model unavailable: {exc})"}
    text = whole_sentences(a.text)
    problem = problem_with(text, p)
    if problem:
        return {"text": template(p), "source": f"written by code (model text rejected: {problem})", "rejected": text}
    return {"text": text, "source": f"written by {a.label} ({a.tier} tier), checked against the plan"}
