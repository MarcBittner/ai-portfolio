"""The two model jobs, each checked by code: write the review, and propose a fix."""

from __future__ import annotations

import json
import re

from searchgate import gate, llm

REVIEW_SYSTEM = (
    "You review search ranking changes. Use only the evidence given. Reply with JSON only: "
    '{"summary": "<two short sentences>", "cite": ["<query id>"], "ask": "<one question for the author>"}'
)
FIX_SYSTEM = (
    "A search ranking change was blocked. Propose a config patch that keeps its benefit and passes "
    'every check. Reply with JSON only: {"patch": {...}, "why": "<one sentence>"}. Allowed keys: '
    "sku_boost, title_boost, desc_boost (0-10), vector_weight (0-1), embedding_dim (8-1536), "
    "split_part_numbers, synonyms (true or false)."
)
_NUMBER = re.compile(r"(?<![a-z\d.])\d+(?:\.\d+)?(?![\d])", re.I)


def evidence(report: dict) -> str:
    changed = {k: v for k, v in report["patch"].items()}
    lines = [f"change: {json.dumps(changed)}", f"gate verdict: {report['verdict']}"]
    lines += [f"failed check: {c['name']}: {c['detail']}" for c in report["checks"] if not c["ok"]]
    lines += [f"{r['cls']} nDCG {r['ndcg']['before']} -> {r['ndcg']['after']}"
              for r in report["classes"]]
    lines += [f"regressed {r['id']} ({r['cls']}) '{r['query']}' {r['before']} -> {r['after']}"
              for r in report["regressions"][:3]]
    return "\n".join(lines)


def verify_review(reply: dict, report: dict, seen: str) -> list[str]:
    """Reasons to reject the model's review; empty means it may be shown."""
    problems = []
    summary, ask = reply.get("summary"), reply.get("ask", "")
    cite = reply.get("cite", [])
    if not isinstance(summary, str) or not summary.strip() or not isinstance(ask, str):
        return ["no summary"]
    if not isinstance(cite, list):
        return ["cite is not a list"]
    shown = {r["id"] for r in report["regressions"][:3]}
    unknown = [str(c) for c in cite if c not in shown]
    unknown += [q for q in re.findall(r"\bq\d{2}\b", f"{summary} {ask}") if q not in shown]
    if unknown:
        problems.append(f"cites queries that are not in the evidence: {', '.join(unknown)}")
    if shown and not cite:
        problems.append("cites no regressed query")
    known = {float(n) for n in _NUMBER.findall(seen)}
    invented = [n for n in _NUMBER.findall(f"{summary} {ask}") if float(n) not in known]
    if invented:
        problems.append(f"states numbers that were not measured: {', '.join(invented)}")
    text = summary.lower()
    approves = re.search(r"\b(safe to (ship|merge)|ready to (ship|merge)|approve[ds]?|lgtm)\b", text)
    if report["verdict"] == "BLOCK" and approves:
        problems.append("recommends shipping a blocked change")
    return problems


def template_review(report: dict) -> dict:
    failed = [c for c in report["checks"] if not c["ok"]]
    o = report["overall"]["ndcg"]
    if not failed:
        summary = (f"All checks pass. Overall nDCG@10 moves {o['before']} -> {o['after']} "
                   "with no query class worse.")
        return {"summary": summary, "cite": [], "ask": "What will you watch after release?"}
    summary = (f"Blocked on {len(failed)} check(s): " + "; ".join(c["name"] for c in failed)
               + f". Overall nDCG@10 {o['before']} -> {o['after']} does not offset that.")
    cite = [r["id"] for r in report["regressions"][:3]]
    ask = ("Can the gain be had without the regressed class paying for it?" if cite
           else "What measured gain justifies the failed check?")
    return {"summary": summary, "cite": cite, "ask": ask}


def review(patch: dict, use_model: bool, visitor: str = "") -> dict:
    report = gate.review(patch)
    out = {"verdict": report["verdict"], "source": "offline rules (model switch off)",
           "rejected": None, **template_review(report)}
    if not use_model:
        return out
    seen = evidence(report)
    try:
        reply = llm.chat(REVIEW_SYSTEM, seen, visitor, max_tokens=150)
    except llm.LimitReached:
        return {**out, "source": "offline rules (model allowance used up, try later)"}
    if reply is None:
        return {**out, "source": llm.label(None)}
    parsed = llm.parse_json(reply.text)
    problems = verify_review(parsed, report, seen) if parsed else ["reply was not JSON"]
    if problems:
        return {**out, "source": llm.label(reply, rejected=True),
                "rejected": {"model": llm.label(reply), "text": reply.text[:600],
                             "reasons": problems}}
    return {**out, "summary": parsed["summary"], "cite": parsed.get("cite", []),
            "ask": parsed.get("ask", ""), "source": llm.label(reply)}


def rule_fix(patch: dict) -> dict:
    """Drop the knobs that caused each failed check, one family at a time, until the gate passes."""
    fixed = {k: v for k, v in patch.items() if k in gate.KNOBS}
    for family in (("embedding_dim",), ("split_part_numbers", "sku_boost"), ("vector_weight",),
                   ("title_boost", "desc_boost")):
        if gate.review(fixed)["verdict"] == "SHIP":
            break
        for key in family:
            fixed.pop(key, None)
    return fixed


def _attempt(by: str, patch: dict, why: str) -> dict:
    report = gate.review(patch)
    return {"by": by, "patch": patch, "why": why, "verdict": report["verdict"],
            "overall": report["overall"]["ndcg"],
            "failed": [c["name"] for c in report["checks"] if not c["ok"]]}


def fix(patch: dict, use_model: bool, visitor: str = "") -> dict:
    report = gate.review(patch)
    attempts = []
    note = None
    if use_model:
        prompt = f"{evidence(report)}\ncurrent baseline: {json.dumps(report['config_before'])}"
        try:
            reply = llm.chat(FIX_SYSTEM, prompt, visitor, max_tokens=120)
        except llm.LimitReached:
            reply, note = None, "model allowance used up, try later"
        parsed = llm.parse_json(reply.text) if reply else None
        proposal = parsed.get("patch") if parsed else None
        if isinstance(proposal, dict) and proposal:
            extra = sorted(set(proposal) - gate.KNOBS)
            try:
                a = _attempt(llm.label(reply), proposal, str(parsed.get("why", ""))[:300])
                attempts.append(a)
                if extra:
                    note = f"the model also tried to edit {', '.join(extra)}"
            except ValueError as e:
                note = f"model patch rejected before measuring: {e}"
        else:
            note = note or ("model reply had no usable patch" if reply else llm.label(None))
    if not attempts or attempts[-1]["verdict"] != "SHIP":
        attempts.append(_attempt("offline rules", rule_fix(patch),
                                 "Revert the knobs behind each failed check and keep the rest."))
    return {"attempts": attempts, "note": note}
