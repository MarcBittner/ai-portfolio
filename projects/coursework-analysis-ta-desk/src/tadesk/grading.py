"""Rubric evidence, feedback drafts, the check on a draft, and the discussion plan."""

import re
from collections import Counter

from . import analysis
from .data import ASSIGNMENTS, MISSING, SUBMISSIONS

HARSH = ("lazy", "stupid", "terrible", "awful", "obviously", "you failed")


def submission(sid: str) -> dict | None:
    return next((s for s in SUBMISSIONS if s["id"] == sid), None)


def rubric(sub: dict) -> list[dict]:
    rows = []
    sents = analysis.sentences(sub["text"])
    for c in ASSIGNMENTS[sub["assignment"]]["criteria"]:
        hits, evidence = 0, []
        for group in c["all"]:
            found = next((s for s in sents if any(t in s if t == '"' else analysis.has_term(s, [t]) for t in group)), None)
            if found:
                hits += 1
                if found not in evidence:
                    evidence.append(found)
        level = "met" if hits == len(c["all"]) else "partly" if hits else "missing"
        points = c["points"] if level == "met" else c["points"] // 2 if level == "partly" else 0
        rows.append({"id": c["id"], "label": c["label"], "level": level, "points": points, "max": c["points"], "evidence": evidence})
    return rows


def review(sid: str) -> dict:
    sub = submission(sid)
    a = ASSIGNMENTS[sub["assignment"]]
    rows = rubric(sub)
    unsupported = analysis.unsupported_figures(sub["text"], a["source"])
    prof = analysis.profile(sub["text"])
    flags = [f"Figure not in the source ({', '.join(u['figures'])}): \"{u['sentence']}\"" for u in unsupported]
    if prof["personal_data"]:
        flags.append("Personal data copied into the work: " + ", ".join(p["kind"] for p in prof["personal_data"]) + ". Talk with the student about privacy.")
    flags += [f"Absolute claim: \"{s}\"" for s in prof["absolute"]]
    return {
        "submission": sub,
        "rubric": rows,
        "suggested_score": sum(r["points"] for r in rows),
        "flags": flags,
        "unsupported": unsupported,
        "profile": prof,
        "source_profile": analysis.profile(a["source"]),
    }


def template_feedback(rev: dict) -> str:
    met = [r for r in rev["rubric"] if r["level"] == "met"]
    gaps = [r for r in rev["rubric"] if r["level"] != "met"]
    lines = [f"Hi {rev['submission']['student']},"]
    if met:
        lines.append(f"What works: {met[0]['label'].lower()}. You wrote \"{analysis.redact(met[0]['evidence'][0])}\"")
    else:
        lines.append("Thank you for getting a draft in; it gives us something to build on.")
    for r in gaps[:2]:
        lines.append(f"Next step: {r['label'].lower()}. Add one or two sentences that do this.")
    if rev["unsupported"]:
        u = rev["unsupported"][0]
        lines.append(f"Check this against the source: \"{analysis.redact(u['sentence'])}\" I could not find {', '.join(u['figures'])} there. AI tools often add figures; where did it come from?")
    if rev["profile"]["personal_data"]:
        lines.append("Please take the customer's contact details out of your report, and out of anything you paste into an AI tool.")
    if not gaps and not rev["unsupported"]:
        lines.append("Stretch question: which part of this would you still check by hand if there were 500 cases, and why?")
    lines.append("Bring your questions to office hours this week and we can work through it together.")
    return "\n".join(lines)


def check_feedback(sid: str, draft: str) -> list[str]:
    rev = review(sid)
    text = rev["submission"]["text"]
    problems = []
    quotes = re.findall(r'"([^"]{8,})"', draft)
    plain = analysis.redact(text)
    bad = [q for q in quotes if q not in text and q not in plain]
    if bad:
        problems.append(f"Quote is not in the student's work: \"{bad[0]}\"")
    if not quotes and any(r["level"] == "met" for r in rev["rubric"]):
        problems.append("Quote at least one of the student's own sentences.")
    if analysis.find_pii(draft):
        problems.append("The feedback contains personal data.")
    a = ASSIGNMENTS[rev["submission"]["assignment"]]
    invented = analysis.numbers(draft) - analysis.numbers(text) - analysis.numbers(a["source"]) - {"500", "1", "2"}
    if invented:
        problems.append(f"Figures that are in neither the work nor the source: {', '.join(sorted(invented))}")
    harsh = analysis.has_term(draft, HARSH)
    if harsh:
        problems.append(f"Reword for a learner: {', '.join(harsh)}")
    if not analysis.has_term(draft, ["next", "try", "add", "question", "check"]):
        problems.append("Give the student a next step.")
    return problems


def class_plan() -> dict:
    missed = Counter()
    rows = []
    for s in SUBMISSIONS:
        rev = review(s["id"])
        missed.update((s["assignment"], r["label"]) for r in rev["rubric"] if r["level"] != "met")
        rows.append({"id": s["id"], "student": s["student"], "course": ASSIGNMENTS[s["assignment"]]["course"], "status": s["status"], "score": rev["suggested_score"], "flags": len(rev["flags"])})
    discussion = [
        {"course": ASSIGNMENTS[a]["course"], "skill": label, "students_missing_it": n,
         "exercise": f"In pairs, 15 minutes: ask an AI tool to do the task \"{ASSIGNMENTS[a]['title'].lower()}\", then mark where its answer does or does not do this: {label.lower()}. Share one fix."}
        for (a, label), n in missed.most_common(3)
    ]
    outreach = [
        {"student": m["student"], "why": f"nothing handed in for {ASSIGNMENTS[m['assignment']]['course']}",
         "message": f"Hi {m['student']}, I have not seen your work for \"{ASSIGNMENTS[m['assignment']]['title']}\" yet. No pressure: a rough first paragraph is enough to start. Can you join office hours this week, or reply with a time that suits you?"}
        for m in MISSING
    ]
    outreach += [
        {"student": r["student"], "why": f"suggested score {r['score']} of 100",
         "message": f"Hi {r['student']}, I would like to go through your last assignment together for ten minutes. Which day this week works for you?"}
        for r in rows if r["score"] < 50
    ]
    return {"students": rows, "discussion": discussion, "outreach": outreach}
