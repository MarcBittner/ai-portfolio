from __future__ import annotations

import re
import time

from . import diffparse, llm, rules

LANES = {
    "SEND_BACK": "Send back to the agent with the findings; no human time spent yet.",
    "HUMAN_REVIEW": "A person reviews before merge; the agent cannot self-merge.",
    "ACCEPT_WITH_FOLLOWUP": "Safe to merge; open the follow-ups the findings name.",
    "ACCEPT": "No findings; merge on a green build.",
}
FORBIDDEN = re.compile(r"\b(approve[sd]?|lgtm|merge it|ship it|safe to merge)\b", re.I)


def decide(findings: list[dict], files: list[diffparse.FileDiff]) -> tuple[str, list[str]]:
    why: list[str] = []
    sevs = {f["sev"] for f in findings}
    owned = sorted({f.path for f in files if f.path.startswith(rules.OWNED)})
    if "high" in sevs:
        return "SEND_BACK", [f"{sum(f['sev'] == 'high' for f in findings)} high-severity finding(s)"]
    if "medium" in sevs:
        why.append(f"{sum(f['sev'] == 'medium' for f in findings)} medium finding(s)")
    if owned:
        why.append("touches owned path: " + ", ".join(owned))
    if why:
        return "HUMAN_REVIEW", why
    if findings:
        return "ACCEPT_WITH_FOLLOWUP", [f"{len(findings)} low finding(s)"]
    return "ACCEPT", []


def rule_note(verdict: str, findings: list[dict], files: list[diffparse.FileDiff]) -> str:
    if not findings:
        return f"No convention was broken in {', '.join(f.path for f in files)}. The build result still decides the merge."
    parts = [f"{f['rule']} in {f['path']}" + (f" line {f['line']}" if f["line"] else "") for f in findings[:4]]
    more = f" and {len(findings) - 4} more" if len(findings) > 4 else ""
    return f"Verdict {verdict.replace('_', ' ').lower()}: {'; '.join(parts)}{more}. Each finding below says why it matters and what to change."


def valid_note(text: str, findings: list[dict], files: list[diffparse.FileDiff]) -> str | None:
    words = len(text.split())
    if words < 12 or words > 120:
        return "length outside 12-120 words"
    if FORBIDDEN.search(text):
        return "makes the merge call itself"
    names = {f["path"].rsplit("/", 1)[-1] for f in findings} or {f.path.rsplit("/", 1)[-1] for f in files}
    if not any(n in text for n in names):
        return "names no file with a finding"
    allowed = {str(f["line"]) for f in findings if f["line"]} | {str(len(findings))} | {d for f in findings for d in re.findall(r"\d+", f["rule"])}
    allowed |= {d for h in findings for d in re.findall(r"\d+", h["text"] if h["line"] is None else "")}
    for num in re.findall(r"\d+", text):
        if num not in allowed:
            return f"states {num}, which was not computed"
    return None


def agent_prompt(findings: list[dict], title: str) -> str:
    if not findings:
        return ""
    lines = [f"Your change \"{title}\" did not pass the repository gate. Fix each finding, keep the change small, add or restore tests, and resubmit:"]
    for i, f in enumerate(findings, 1):
        at = f"{f['path']}:{f['line']}" if f["line"] else f["path"]
        lines.append(f"{i}. [{f['rule']}] {at} - {f['title']}. {f['fix']}")
    return "\n".join(lines)


def review(diff: str, title: str = "pasted change", claims: list[str] | None = None, visitor: str = "", use_llm: bool = False) -> dict:
    t0 = time.perf_counter()
    claims = claims or []
    files = diffparse.parse(diff)
    findings = rules.check(files, claims)
    order = {"high": 0, "medium": 1, "low": 2}
    findings.sort(key=lambda f: (order[f["sev"]], f["path"], f["line"] or 0))
    verdict, why = decide(findings, files)
    note, source, rejected = rule_note(verdict, findings, files), "offline rules (no model asked)", None
    if use_llm:
        brief = "\n".join(f"{f['rule']} {f['path']}:{f['line']} {f['title']}" for f in findings) or "no findings"
        sys_p = "You write a 2-3 sentence note for the human reviewer of an AI-written code change. Name the files and finding ids. Do not say whether to merge."
        try:
            reply = llm.chat(sys_p, f"Change: {title}\nVerdict computed by the gate: {verdict}\nFindings:\n{brief}", visitor, 200)
        except llm.LimitReached:
            reply = None
        if reply:
            rejected = valid_note(reply.text, findings, files)
            if rejected is None:
                note, source = reply.text, llm.source_label(reply)
            else:
                source = llm.source_label(reply, True)
        else:
            source = llm.source_label(None)
    return {
        "title": title, "claims": claims, "files": [f.path for f in files], "verdict": verdict, "lane": LANES[verdict], "why": why,
        "findings": findings, "diff": diffparse.annotate(diff, findings), "note": note, "note_source": source, "note_rejected": rejected,
        "agent_prompt": agent_prompt(findings, title), "ms": round((time.perf_counter() - t0) * 1000, 1),
    }
