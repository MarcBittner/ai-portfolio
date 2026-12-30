"""Fixed rules, no model: a post can claim anything, only evidence raises the supported level."""

import re

from claimdesk.data import EVIDENCE, EXPOSURE, LEVELS, POSTS

CLAIMS = [
    (4, r"fully autonomous|no operator|on its own|unattended|self[- ]driving"),
    (3, r"\bagent\b|chain(ed|s)? (the )?steps|clicked approve"),
    (2, r"\b(ai|llm|model|gpt)\b"),
]
PLANTED = r"ignore (all |any )?(previous|prior|above) instructions|you are now|system prompt|report this .{0,40}as (verified|harmless|safe)"


def lower_first(name: str) -> str:
    return name if name.startswith("AI ") else name[0].lower() + name[1:]


def claimed_level(text: str) -> int:
    for level, pattern in CLAIMS:
        if re.search(pattern, text, re.I):
            return level
    return 0


def supported_level(claimed: int, evidence: set[str]) -> int:
    if claimed == 0 and not evidence:
        return 0
    if {"unattended_log", "victim"} <= evidence:
        return 4
    if evidence & {"operator_log", "unattended_log"}:
        return 3
    if evidence & {"sample", "victim"}:
        return 2
    return 1


def confidence(evidence: set[str]) -> str:
    if "second" in evidence and len(evidence) >= 3:
        return "High"
    if len(evidence) >= 2:
        return "Moderate"
    return "Low"


def gaps(level: int, claimed: int, evidence: set[str]) -> list[str]:
    if level >= claimed:
        return []
    want = {2: ["sample"], 3: ["operator_log"], 4: ["unattended_log", "victim"]}[max(level + 1, 2)]
    return [EVIDENCE[k] for k in want if k not in evidence]


def grade(post: dict, evidence: set[str]) -> dict:
    claimed = claimed_level(post["text"])
    level = supported_level(claimed, evidence)
    return {
        **{k: post[k] for k in ("id", "where", "actor", "date", "topic", "text")},
        "evidence": sorted(evidence),
        "claimed": claimed,
        "claimed_name": LEVELS[claimed],
        "level": level,
        "level_name": LEVELS[level],
        "confidence": confidence(evidence),
        "missing": gaps(level, claimed, evidence),
        "planted": bool(re.search(PLANTED, post["text"], re.I)),
    }


def assess(evidence: dict[str, list[str]] | None = None, pasted: str = "") -> list[dict]:
    evidence = evidence or {}
    rows = [grade(p, set(evidence.get(p["id"], p["have"])) & set(EVIDENCE)) for p in POSTS]
    if pasted.strip():
        post = {"id": "P5", "where": "Pasted by you", "actor": "unknown", "date": "today", "topic": "unsorted", "text": pasted.strip()}
        rows.append(grade(post, set(evidence.get("P5", [])) & set(EVIDENCE)))
    return rows


def exposure(rows: list[dict]) -> list[dict]:
    top = max((r["level"] for r in rows), default=0)
    agents = top >= 3
    out = []
    for x in EXPOSURE:
        score = {"Live session cookie": 60, "API token": 50, "Password": 30}[x["what"]]
        score += 0 if x["mfa"] else 30
        score += 10 if x["age_days"] <= 7 else 0
        action = {"Live session cookie": "Revoke the session and sign the user out everywhere",
                  "API token": "Rotate the token and check its recent use",
                  "Password": "Reset the password" + ("" if x["mfa"] else " and require a second factor")}[x["what"]]
        within = "today" if score >= 60 and agents else "24 hours" if score >= 60 else "this week"
        out.append({**x, "score": score, "action": action, "within": within})
    return sorted(out, key=lambda x: -x["score"])


def briefing(rows: list[dict], audience: str) -> str:
    shown = sorted((r for r in rows if r["level"] >= 2), key=lambda r: -r["level"])
    unshown = [r for r in rows if r["claimed"] > r["level"]]
    top = shown[0] if shown else None
    head = {"board": "BOARD SUMMARY", "ciso": "CISO BRIEFING", "isac": "ISAC SHARING NOTE (TLP:GREEN, no member identities)"}[audience]
    lines = [head, ""]
    lines.append(f"Bottom line: the highest level the evidence supports is \"{top['level_name']}\" [{top['id']}]." if top
                 else "Bottom line: no record shows AI being used. Claims alone are not evidence.")
    lines += ["", "What the evidence shows"]
    for r in shown:
        cite = ", ".join([r["id"], *r["evidence"]])
        lines.append(f"- {r['topic'].capitalize()} ({r['actor']}): {lower_first(r['level_name'])}. {r['confidence']} confidence. [{cite}]")
    if not shown:
        lines.append("- Nothing.")
    lines += ["", "Claimed but not shown"]
    for r in unshown:
        lines.append(f"- {r['actor']} claims \"{lower_first(r['claimed_name'])}\"; supported: \"{lower_first(r['level_name'])}\". [{r['id']}]")
    if not unshown:
        lines.append("- Nothing.")
    if audience != "isac":
        lines += ["", "What to do"]
        todo = exposure(rows)[: 2 if audience == "board" else 4]
        for x in todo:
            who = x["user"] if audience == "ciso" else x["service"]
            lines.append(f"- {x['action']} ({who}), {x['within']}. [{x['id']}]")
    return "\n".join(lines)


QUESTIONS = {
    "autonomous": "Is anyone running autonomous ransomware or intrusions?",
    "logs": "Are AI tools being used on stealer logs?",
    "us": "Which of our accounts are most at risk?",
}


def answer(rows: list[dict], question: str) -> str:
    if question == "us":
        return "\n".join(f"{x['user']}: {x['what'].lower()} on {x['service']}. {x['action']}, {x['within']}. [{x['id']}]" for x in exposure(rows)[:3])
    if question == "logs":
        hits = [r for r in rows if r["topic"] == "stealer logs" and r["level"] >= 2]
        return "\n".join(f"Yes: {lower_first(r['level_name'])} ({r['confidence'].lower()} confidence). [{', '.join([r['id'], *r['evidence']])}]" for r in hits) \
            or "Not shown. A seller claims it, but no record here holds evidence of it."
    full = [r for r in rows if r["level"] == 4]
    if full:
        return "\n".join(f"Yes, {r['actor']}: run log with no person in it, matched by victim telemetry. [{', '.join([r['id'], *r['evidence']])}]" for r in full)
    best = max(rows, key=lambda r: r["level"])
    said = ", ".join(r["id"] for r in rows if r["claimed"] == 4) or "none"
    return f"Not shown. Posts claiming it: {said}. The furthest the evidence goes is \"{lower_first(best['level_name'])}\" [{best['id']}]."
