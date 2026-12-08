"""Investor-brief talking points: the model phrases computed findings; ids and numbers are checked by code."""
from __future__ import annotations

import re

from . import llm

SYSTEM = ("You write four short talking points for a founder to use with investors about a technical review. "
          "Use only the facts given. Cite each finding by its id like F-1. Copy numbers exactly. Do not add numbers or claims.")


def facts(rev: dict, limit: int = 3) -> dict:
    reg = rev["register"][:limit]
    return {
        "findings": [{"id": r["id"], "title": r["title"], "affected": r["affected"], "risk": r["risk"], "phase": r["phase"],
                      "fix": r["fix"]} for r in reg],
        "total_findings": len(rev["register"]),
        "creators": rev["dataset"]["creators"],
        "fragile_ok": rev["fragile"]["ok"],
        "corr_before": rev["fragile"]["rank_corr_vs_clean"],
        "corr_after": rev["hardened"]["rank_corr_vs_clean"],
        "scored_after": rev["hardened"]["scored"],
    }


def prompt(f: dict) -> str:
    lines = [f"{x['id']}: {x['title']}, {x['affected']} of {f['creators']} creators affected, risk {x['risk']}, "
             f"fix: {x['fix']}." for x in f["findings"]]
    run = "The inherited job completes." if f["fragile_ok"] else "The inherited job crashes and produces no scores."
    return (f"{f['total_findings']} findings in total. Top three: " + " ".join(lines) + f" {run} "
            f"After hardening, {f['scored_after']} of {f['creators']} creators are scored.")


def template(f: dict) -> str:
    out = []
    for x in f["findings"]:
        out.append(f"- {x['id']} {x['title']}: {x['affected']} of {f['creators']} creators affected; fix: {x['fix'].rstrip('.')} ({x['phase']}).")
    run = "today the job crashes and produces no scores" if not f["fragile_ok"] else "today the job completes but is unreliable"
    out.append(f"- After hardening, {f['scored_after']} of {f['creators']} creators are scored; {run}.")
    return "\n".join(out)


def allowed(f: dict) -> tuple[set[str], set[str]]:
    ids = {x["id"] for x in f["findings"]}
    nums = {str(f[k]) for k in ("total_findings", "creators", "scored_after")}
    for x in f["findings"]:
        nums |= {str(x["affected"]), str(x["risk"])}
        nums |= set(re.findall(r"\d+", x["phase"] + x["fix"] + x["title"]))
    nums |= {n.lstrip("F-") for n in ids}
    return ids, nums


def problems(text: str, f: dict) -> list[str]:
    ids, nums = allowed(f)
    bad = [i for i in re.findall(r"F-\d+", text) if i not in ids]
    stripped = re.sub(r"F-\d+", "", text)
    bad += [n for n in re.findall(r"\d+(?:\.\d+)?", stripped) if n not in nums]
    return bad


def write(rev: dict, visitor: str = "") -> dict:
    f = facts(rev)
    reply, limit = None, None
    try:
        reply = llm.chat(SYSTEM, prompt(f), visitor=visitor, max_tokens=170)
    except llm.LimitReached as e:
        limit = e.limit
    if reply is not None:
        bad = problems(reply.text, f)
        if not bad:
            return {"text": reply.text, "source": llm.source_label(reply), "tier": reply.tier, "rejected": [], "facts": f}
        return {"text": template(f), "source": llm.source_label(reply, used_fallback=True), "tier": "offline", "rejected": bad, "facts": f}
    src = ("offline template (the shared model is busy with other visitors)" if limit == "busy"
           else "offline template (visitor limit reached)" if limit else "offline template (no model answered)")
    return {"text": template(f), "source": src, "tier": "offline", "rejected": [], "facts": f}
