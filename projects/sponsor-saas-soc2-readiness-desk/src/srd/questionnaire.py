"""Enterprise security questionnaire: code picks the controls and the verdict, the model only words the answer."""
from __future__ import annotations

import re

from . import llm

QUESTIONS = [
    {"id": "Q1", "text": "Do you enforce MFA and single sign-on for all staff, and are shared accounts prohibited?", "controls": ["CC6.1", "CC6.2"]},
    {"id": "Q2", "text": "How do you make sure one customer can never see another customer's campaign data?", "controls": ["CC6.3", "C1.1"]},
    {"id": "Q3", "text": "Are exports, sharing and role changes logged so they can be reviewed after an incident?", "controls": ["CC7.2"]},
    {"id": "Q4", "text": "Are all customer data backed up, and have you tested a restore?", "controls": ["A1.2", "A1.3"]},
    {"id": "Q5", "text": "How are code changes reviewed before they reach production?", "controls": ["CC8.1"]},
    {"id": "Q6", "text": "How do you store the credentials for your data partners?", "controls": ["CC6.7"]},
    {"id": "Q7", "text": "Do you have a documented incident response plan and on-call coverage?", "controls": ["CC7.3", "CC7.4"]},
    {"id": "Q8", "text": "How do you validate inbound partner data and the accuracy of your predictive features?", "controls": ["PI1.2", "ML.1"]},
]
KEYWORDS = {
    "CC6.1": r"\bmfa|sso|single sign|authenti|shared account", "CC6.3": r"tenant|isolat|least privilege|role", "CC6.2": r"offboard|deprovision|joiner|leaver",
    "C1.1": r"tenant|isolat|confidential|see another", "CC7.2": r"audit|log", "CC7.3": r"incident|detect|alert",
    "CC7.4": r"incident|on-call|runbook", "CC8.1": r"code review|deploy|change management|pull request|release",
    "A1.2": r"backup", "A1.3": r"restore|recovery|disaster", "CC6.7": r"credential|secret|token|encrypt",
    "PI1.2": r"validat|ingest|feed|data quality", "ML.1": r"model|predict|forecast|backtest",
}
SYSTEM = ("You draft a two-sentence answer to an enterprise security questionnaire for a supplier. The verdict is given and "
          "must not be changed. Use only the facts. Cite controls like CC6.1 and findings like F-2. Copy numbers exactly. Add no claims.")
NEGATION = re.compile(r"\b(not|no|never|gap|partial|missing|without|cannot|isn't|aren't|none)\b", re.I)
UNSUPPORTED = re.compile(r"certif|type (ii|2)\b|iso ?27001|penetration test|pen test|attest|audited by", re.I)
OVERCLAIM = re.compile(r"\b(fully|always|completely|every|all customers|guarantee)\b|^yes\b", re.I)


def match(text: str) -> list[str]:
    return [c for c, pat in KEYWORDS.items() if re.search(pat, text, re.I)]


def question_by_id(qid: str) -> dict | None:
    return next((q for q in QUESTIONS if q["id"] == qid), None)


def facts(controls: list[str], rev: dict, question: str) -> dict:
    by = {c["id"]: c for c in rev["criteria"]}
    items = [{"id": c, "name": by[c]["name"], "status": by[c]["status"], "findings": by[c]["findings"], "evidence": by[c]["evidence"]}
             for c in controls]
    gaps = [i for i in items if i["status"] == "gap"]
    reg = {r["id"]: r for r in rev["register"]}
    phases = sorted({reg[f]["phase"] for i in gaps for f in i["findings"]})
    verdict = "Yes" if not gaps else ("No" if len(gaps) == len(items) else "Partial")
    return {"question": question, "verdict": verdict, "controls": items, "plan": phases}


def prompt(f: dict) -> str:
    lines = [f"{c['id']} ({c['name']}): {'in place' if c['status'] == 'pass' else 'gap ' + ', '.join(c['findings']) + ': ' + c['evidence']}"
             for c in f["controls"]]
    plan = f" Remediation plan: {'; '.join(f['plan'])}." if f["plan"] else ""
    fids = sorted({x for c in f["controls"] for x in c["findings"]})
    cite = f" Finding ids you may cite: {', '.join(fids)}." if fids else ""
    return f"Question: {f['question']}\nVerdict: {f['verdict']}\nFacts:\n" + "\n".join(lines) + plan + cite


def template(f: dict) -> str:
    if f["verdict"] == "Yes":
        return "Yes. " + " ".join(f"{c['id']}: {c['name'].lower()} is in place." for c in f["controls"])
    ok = [c["id"] for c in f["controls"] if c["status"] == "pass"]
    out = [f"{f['verdict']}."]
    if ok:
        out.append(f"{', '.join(ok)} in place.")
    groups: dict[tuple, list[dict]] = {}
    for c in f["controls"]:
        if c["status"] == "gap":
            groups.setdefault((tuple(c["findings"]), c["evidence"]), []).append(c)
    for (fids, ev), cs in groups.items():
        out.append(f"{', '.join(c['id'] for c in cs)}: gap ({', '.join(fids)}): {ev}.")
    if f["plan"]:
        out.append(f"Planned: {'; '.join(f['plan'])}.")
    return " ".join(out)


def allowed(f: dict) -> tuple[set[str], set[str], set[str]]:
    cids = {c["id"] for c in f["controls"]}
    fids = {x for c in f["controls"] for x in c["findings"]}
    text = " ".join(c["evidence"] + " " + c["id"] for c in f["controls"]) + " " + " ".join(f["plan"]) + " " + " ".join(fids)
    return cids, fids, set(re.findall(r"\d+(?:\.\d+)?", text))


def problems(text: str, f: dict) -> list[str]:
    cids, fids, nums = allowed(f)
    bad = [c for c in re.findall(r"\b(?:CC|A|C|PI|ML)\d\.\d\b", text) if c not in cids]
    bad += [x for x in re.findall(r"F-\d+", text) if x not in fids]
    stripped = re.sub(r"\b(?:CC|A|C|PI|ML)\d\.\d\b|F-\d+|SOC 2", "", text)
    bad += [n for n in re.findall(r"\d+(?:\.\d+)?", stripped) if n not in nums]
    if UNSUPPORTED.search(text):
        bad.append("claims something the evidence does not show")
    if f["verdict"] == "Yes" and NEGATION.search(text):
        bad.append("contradicts verdict: says Yes but names a gap")
    if f["verdict"] != "Yes" and OVERCLAIM.search(text):
        bad.append(f"contradicts verdict: overclaims on a {f['verdict']}")
    return bad


def answer(question: str, controls: list[str], rev: dict, visitor: str = "") -> dict:
    if not controls:
        return {"verdict": "No evidence", "text": "No control in this assessment covers this question; it is escalated to a human and no answer is drafted.",
                "source": "abstained (no mapped control)", "tier": "offline", "rejected": [], "controls": [], "plan": []}
    f = facts(controls, rev, question)
    reply, limit = None, None
    try:
        reply = llm.chat(SYSTEM, prompt(f), visitor=visitor, max_tokens=60)
    except llm.LimitReached as e:
        limit = e.limit
    base = {"verdict": f["verdict"], "controls": f["controls"], "plan": f["plan"]}
    if reply is not None:
        bad = problems(reply.text, f)
        if not bad:
            return {**base, "text": reply.text, "source": llm.source_label(reply), "tier": reply.tier, "rejected": []}
        return {**base, "text": template(f), "source": llm.source_label(reply, used_fallback=True), "tier": "offline", "rejected": bad}
    src = ("offline template (the shared model is busy with other visitors)" if limit == "busy"
           else "offline template (visitor limit reached)" if limit else "offline template (no model answered)")
    return {**base, "text": template(f), "source": src, "tier": "offline", "rejected": []}
