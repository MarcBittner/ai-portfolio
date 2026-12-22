import re

from .data import AUDIENCES, SENSITIVITY, TOOLS

SHARE_SAVED = 0.4
EFFORT = {"low": 1, "medium": 2, "high": 3}

GATES = {
    "public": ("open", "Any approved tool"),
    "internal": ("open", "Approved business account only"),
    "confidential": ("care", "Approved business account, practice on made-up records"),
    "personal": ("hold", "Governance and HR review before any pilot"),
}


def score(uc: dict) -> dict:
    hours = uc["people"] * uc["per_week"] * uc["minutes"] * SHARE_SAVED / 60
    gate, rule = GATES[uc["sensitivity"]]
    return {**uc, "hours_saved": round(hours, 1), "priority": round(hours / EFFORT[uc["effort"]], 1), "gate": gate, "rule": rule, "sensitivity_label": SENSITIVITY[uc["sensitivity"]]}


def rank(use_cases: list[dict]) -> list[dict]:
    ranked = sorted((score(u) for u in use_cases), key=lambda u: (u["gate"] == "hold", -u["priority"]))
    for i, u in enumerate(ranked):
        u["rank"] = i + 1
    return ranked


def practice_prompt(uc: dict) -> str:
    return "\n".join([
        f"You are helping the {uc['team']} team at a wholesale distributor.",
        f"Situation: {uc['need']}",
        f"Task: {uc['name'].lower()}, using only the facts I paste below.",
        f"Format: {uc['output']}, in plain words.",
        "Check: list anything you were not told and had to guess. Do not invent names, amounts or dates.",
        "Facts (made-up record): <paste here>",
    ])


def safeguards(uc: dict) -> list[str]:
    items = [
        "Privacy: paste no card, bank, government ID or health details.",
        "Accuracy: compare every name, number and date with the system of record.",
        "Human oversight: a person reads and sends. The tool never sends on its own.",
    ]
    if uc["sensitivity"] in ("confidential", "personal"):
        items.append("Confidentiality: use made-up records in class; real ones only in the approved business account.")
    if uc["sensitivity"] == "personal":
        items.append("Bias: a second reviewer compares wording across people before any of it is used.")
    return items


def build_kit(uc: dict, audience: str, tool: str) -> dict:
    a, tool_name = AUDIENCES[audience], TOOLS[tool]
    start, agenda = 0, []
    for minutes, title in a["agenda"]:
        agenda.append({"start": start, "minutes": minutes, "title": title.format(team=uc["team"], name=uc["name"].lower())})
        start += minutes
    aid = [
        f"Open your company's approved {tool_name} workspace, not a personal account.",
        "Paste the practice prompt and replace the last line with your record.",
        "Read the guesses it lists and correct them.",
        "Check names, numbers and dates against the ERP or CRM.",
        a["takeaway"],
    ]
    kit = {"title": f"{a['label']}: {uc['name']}", "tool": tool_name, "minutes": a["minutes"], "gate": score(uc)["gate"], "rule": score(uc)["rule"], "agenda": agenda, "prompt": practice_prompt(uc), "job_aid": aid, "safeguards": safeguards(uc)}
    kit["handout"] = handout(kit)
    return kit


def handout(kit: dict) -> str:
    lines = [f"# {kit['title']}", "", f"Tool: {kit['tool']}. Length: {kit['minutes']} minutes. Data rule: {kit['rule']}.", "", "## Agenda"]
    lines += [f"- {s['start']:02d} min ({s['minutes']} min): {s['title']}" for s in kit["agenda"]]
    lines += ["", "## Practice prompt", "```", kit["prompt"], "```", "", "## Job aid"]
    lines += [f"{i}. {s}" for i, s in enumerate(kit["job_aid"], 1)]
    lines += ["", "## Responsible use"] + [f"- {s}" for s in kit["safeguards"]]
    return "\n".join(lines) + "\n"


SENSITIVE = [
    ("Card number", re.compile(r"\b\d(?:[ -]?\d){12,15}\b")),
    ("US Social Security number", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("Email address", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("Phone number", re.compile(r"(?<!\d)(?:\(\d{3}\)\s?|\d{3}[-. ])\d{3}[-. ]\d{4}(?!\d)")),
    ("Money amount", re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?")),
    ("Pay or health detail", re.compile(r"\b(?:salary|wage|diagnosis|medical|disability)\b", re.I)),
]
BLOCKING = {"Card number", "US Social Security number", "Pay or health detail"}

PARTS = [
    ("Role", r"\b(you are|act as|as an? )", "Say who the tool is helping: \"You are helping our finance team.\""),
    ("Context", r"\b(situation|context|background|because|customer|client)\b", "Give the situation in one sentence."),
    ("Task", r"\b(write|draft|summari[sz]e|explain|compare|list|create|rewrite)\b", "Start with a verb: write, summarise, compare."),
    ("Format", r"\b(format|bullet|table|email|lines|words|short|paragraph)\b", "Say what shape you want back."),
    ("Self-check", r"\b(guess|assum|not told|do not invent|don't invent|unsure|verify)", "Ask it to list what it had to guess."),
]


def check_prompt(text: str) -> dict:
    findings, redacted = [], text
    for label, pattern in SENSITIVE:
        hits = pattern.findall(redacted)
        if hits:
            findings.append({"type": label, "count": len(hits), "blocking": label in BLOCKING})
            redacted = pattern.sub(f"[{label.lower()} removed]", redacted)
    parts = [{"name": n, "present": bool(re.search(p, text, re.I)), "tip": tip} for n, p, tip in PARTS]
    if any(f["blocking"] for f in findings):
        verdict = "Stop: remove this before it goes into any tool"
    elif findings:
        verdict = "Check: allowed only in the approved business account"
    else:
        verdict = "No confidential data spotted"
    return {"verdict": verdict, "findings": findings, "parts": parts, "score": sum(p["present"] for p in parts), "redacted": redacted}


def follow_up(t: dict) -> dict:
    rate = t["week4"] / t["seats"] if t["seats"] else 0
    if rate < 0.6:
        status, action = "Dropping off", "30-minute refresher on their own task, then weekly office hours"
    elif t["wrong_answers"] >= 3:
        status, action = "Accuracy risk", "Coaching on checking answers against the system of record"
    elif t["confidence"] < 3:
        status, action = "Unsure", "Pair each person with a confident user for two weeks"
    else:
        status, action = "On track", "Collect one example to show leadership and add the next use case"
    return {**t, "adoption_pct": round(rate * 100), "change": t["week4"] - t["week1"], "status": status, "action": action}
