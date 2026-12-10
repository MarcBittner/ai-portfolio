"""Answers to a bank's security questions. A model drafts; code checks the draft against the review and rejects overclaims."""

from __future__ import annotations

import json
import re

from launch import llm, tenant

QUESTIONS = {
    "encrypt": {"text": "Is our data encrypted with keys that no other customer shares?", "controls": ["KEY"]},
    "access": {"text": "Who at your company can get into our production data, and how?", "controls": ["SSO", "ADM"]},
    "region": {"text": "If a whole cloud region goes down, how fast are we back and what do we lose?", "controls": ["DR", "RPO", "TEST"]},
    "logs": {"text": "How long do you keep audit logs?", "controls": ["LOG"]},
}

SYSTEM = (
    "You answer a bank security team's question using only the findings given. Reply with JSON only: "
    '{"claim":"yes"|"partly"|"no","answer":"<at most two plain sentences>","cites":["<finding id>"]}. '
    "claim is yes only if every finding is MET, no if none is MET, otherwise partly. Cite every finding."
)


class Rejected(Exception):
    pass


def expected_claim(found: list[dict]) -> str:
    met = sum(c["passed"] for c in found)
    return "yes" if met == len(found) else "no" if met == 0 else "partly"


def findings(settings: dict, qid: str) -> list[dict]:
    by_id = {c["id"]: c for c in tenant.review(settings)}
    return [by_id[i] for i in QUESTIONS[qid]["controls"]]


def built_in(found: list[dict]) -> dict:
    claim = expected_claim(found)
    met = [f"{c['title'].lower()} ({c['evidence']})" for c in found if c["passed"]]
    gaps = [c["fix"][0].lower() + c["fix"][1:] for c in found if not c["passed"]]
    parts = []
    if met:
        parts.append("In place: " + "; ".join(met) + ".")
    if gaps:
        parts.append("Still to do: " + "; ".join(gaps) + ".")
    return {"claim": claim, "answer": " ".join(parts), "cites": [c["id"] for c in found]}


def check(found: list[dict], draft: dict) -> None:
    if not isinstance(draft, dict) or not isinstance(draft.get("answer"), str) or not draft["answer"].strip():
        raise Rejected("the draft has no answer text")
    want = expected_claim(found)
    if draft.get("claim") != want:
        raise Rejected(f"it claims '{draft.get('claim')}' but the review says '{want}'")
    cites = draft.get("cites")
    ids = {c["id"] for c in found}
    if not isinstance(cites, list) or not cites or not all(isinstance(c, str) for c in cites):
        raise Rejected("it cites no finding")
    if set(cites) - ids:
        raise Rejected(f"it cites something outside the findings: {', '.join(sorted(set(cites) - ids))}")
    missing = [c["id"] for c in found if not c["passed"] and c["id"] not in cites]
    if missing:
        raise Rejected(f"it leaves out the open gap: {', '.join(missing)}")
    known = set(re.findall(r"\d+", " ".join(c["title"] + " " + c["evidence"] + " " + c["fix"] for c in found))) | {"2"}
    invented = sorted(set(re.findall(r"\d+", draft["answer"])) - known)
    if invented:
        raise Rejected(f"it states a number that is not in the evidence: {', '.join(invented)}")


def parse(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise Rejected("the reply was not JSON")
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError as exc:
        raise Rejected("the reply was not valid JSON") from exc


def answer(settings: dict, qid: str, use_model: bool, visitor: str = "") -> dict:
    found = findings(settings, qid)
    out = {"question": QUESTIONS[qid]["text"], "findings": found, "source": "built-in", "tier": "", "model": "", "note": ""}
    if use_model:
        lines = "\n".join(f"{c['id']}: {c['title']} -> {'MET' if c['passed'] else 'NOT MET, fix: ' + c['fix']} [{c['evidence']}]" for c in found)
        met = sum(c["passed"] for c in found)
        prompt = f"Question: {QUESTIONS[qid]['text']}\nFindings:\n{lines}\n{met} of {len(found)} are MET, so claim is \"{expected_claim(found)}\"."
        try:
            reply = llm.chat(SYSTEM, prompt, visitor, max_tokens=160, timeout=60.0)
            out["tier"], out["model"] = reply["tier"], reply["model"]
            draft = parse(reply["text"])
            check(found, draft)
            return out | draft | {"source": "model"}
        except llm.GatewayUnavailable:
            out["note"] = "The model was not available, so this is the built-in answer."
        except Rejected as exc:
            out["note"] = f"The model's draft was rejected because {exc}. This is the built-in answer."
    return out | built_in(found)


OVERCLAIMS = [
    {"id": "all-good", "title": "Says yes while a gap is open", "question": "region",
     "draft": {"claim": "yes", "answer": "Yes, we fail over to a second region.", "cites": ["DR", "RPO", "TEST"]}},
    {"id": "hides-gap", "title": "Leaves the gap out", "question": "access",
     "draft": {"claim": "partly", "answer": "Everyone signs in through your single sign-on.", "cites": ["SSO"]}},
    {"id": "made-up", "title": "Invents a number", "question": "logs",
     "draft": {"claim": "no", "answer": "We keep audit logs for 7 years.", "cites": ["LOG"]}},
]


def try_overclaim(oid: str) -> dict:
    bad = next(b for b in OVERCLAIMS if b["id"] == oid)
    found = findings(tenant.TENANTS["bank-draft"]["settings"], bad["question"])
    try:
        check(found, bad["draft"])
    except Rejected as exc:
        return {"title": bad["title"], "draft": bad["draft"]["answer"], "accepted": False, "reason": str(exc)}
    return {"title": bad["title"], "draft": bad["draft"]["answer"], "accepted": True, "reason": ""}
