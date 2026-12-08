"""The review note: a model words it, code checks it against the computed facts."""
from __future__ import annotations

import re

from . import llm

SYSTEM = ("You are a code reviewer on a platform team. Write 2 short sentences for the pull request: what the change does and the main risk. "
          "Use only the facts given. Start the first sentence with the path of the changed file. Do not say whether to merge.")


def rules_note(facts: dict) -> str:
    files = ", ".join(facts["files"][:3])
    if facts["gates"]:
        g = facts["gates"][0]
        return f"Changes {files}. Blocked by {g['id']} ({g['name']}): {g['detail']}."
    if not facts["artifacts"]:
        return f"Changes {files}. No shipped artifact changes, so there is nothing to rebuild or roll back."
    return f"Changes {files}; {len(facts['artifacts'])} artifact(s) rebuild reproducibly. Risk score {facts['score']}."


def validate(text: str, facts: dict) -> str | None:
    if len(text) > 500 or len(text) < 30:
        return "length out of range"
    if not any(f in text for f in facts["files"]):
        return "names none of the changed files"
    if re.search(r"\b(merge|approve|lgtm|ship it)\b", text, re.I):
        return "makes the merge call, which belongs to the policy"
    allowed = {str(facts["score"]), str(len(facts["files"])), str(len(facts["artifacts"]))} | set(re.findall(r"\d+", " ".join(facts["files"] + [g["detail"] for g in facts["gates"]])))
    stray = [n for n in re.findall(r"\b\d+\b", text) if n not in allowed and len(n) > 1]
    if stray:
        return f"states numbers that were not computed: {stray[0]}"
    return None


def note(facts: dict, visitor: str, use_llm: bool) -> dict:
    fallback = rules_note(facts)
    if not use_llm or not llm.enabled():
        return {"text": fallback, "source": "offline rules" + ("" if use_llm else " (model not requested)"), "rejected": None, "tokens": 0}
    prompt = (f"Files: {', '.join(facts['files'])}\nArtifacts rebuilt: {len(facts['artifacts'])}\nRisk score: {facts['score']}\n"
              f"Gate findings: {'; '.join(g['detail'] for g in facts['gates']) or 'none'}\nDiff:\n" + "\n".join(facts["diff"][:30]))
    try:
        reply = llm.chat(SYSTEM, prompt, visitor, max_tokens=110)
    except llm.LimitReached:
        return {"text": fallback, "source": "offline rules (model allowance used up; come back later)", "rejected": None, "tokens": 0}
    if reply is None:
        return {"text": fallback, "source": llm.source_label(None), "rejected": None, "tokens": 0}
    bad = validate(reply.text, facts)
    toks = (len(prompt) + len(SYSTEM) + len(reply.text)) // 4
    if bad:
        return {"text": fallback, "source": llm.source_label(reply, True), "rejected": {"text": reply.text, "reason": bad, "model": llm.source_label(reply)}, "tokens": toks}
    return {"text": reply.text, "source": llm.source_label(reply), "rejected": None, "tokens": toks}
