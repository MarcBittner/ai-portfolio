"""Model-written summary of a run. Any number it states must be one the code computed."""

from __future__ import annotations

import re

from . import llm

SYSTEM = (
    "You write the note a data engineer sends to a financial modeler after a reconciliation "
    "run. Three short sentences: what happened, the biggest problem, the next step. Use only "
    "the numbers given and invent none."
)


def facts(report: dict) -> str:
    lines = [f"status: {report['status']}"]
    lines += [f"{n} rows: {i['rows']}" for n, i in report["inputs"].items()]
    lines += [f"{k} breaks: {v}" for k, v in report["counts"].items()]
    if "matched" in report["stats"]:
        lines.append(f"matched trades: {report['stats']['matched']}")
    lines += [f"gate failure: {f}" for f in report["failures"][:4]]
    return "\n".join(lines)


def template(report: dict) -> str:
    if report["status"] == "blocked":
        return (f"The run was blocked and nothing was published. First problem: "
                f"{report['failures'][0]}. Fix the mapping or ask for a corrected export.")
    if report["status"] == "clean":
        return "Both files agree on every trade. No action needed."
    kind, n = max(report["counts"].items(), key=lambda kv: kv[1])
    return (f"The run matched {report['stats']['matched']} trades and found "
            f"{report['stats']['breaks']} breaks. The largest group is {kind} ({n}). "
            "Review that group first.")


def numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def unsupported(text: str, given: str) -> list[str]:
    return sorted(numbers(text) - numbers(given))


def narrate(report: dict, use_model: bool, visitor: str = "") -> dict:
    out = {"text": template(report), "source": "template", "tier": None, "label": "", "note": ""}
    if not use_model:
        return out
    given = facts(report)
    try:
        r = llm.chat(SYSTEM, given, visitor, max_tokens=110)
    except llm.GatewayUnavailable as exc:
        out["note"] = f"model unavailable, template used: {exc}"[:200]
        return out
    invented = unsupported(r["text"], given)
    if invented:
        out["note"] = ("model summary rejected: it stated numbers the run did not compute ("
                       + ", ".join(invented[:5]) + ")")
        out.update(tier=r["tier"], label=r["label"])
        return out
    return {"text": r["text"].strip(), "source": "model", "tier": r["tier"],
            "label": r["label"], "note": ""}
