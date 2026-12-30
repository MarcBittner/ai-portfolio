"""Label the request, filter what the person may read, pick a model, explain the decision."""

import re

from .data import ARTICLES, LABEL_NAMES, LABELS, MODELS, MONTH, PEOPLE, TOOLS

STALE_BEFORE = "2026-07-01"
EXPORT = re.compile(r"CUI//SP-EXPT|\bITAR\b|export[- ]controlled|\bwaveguide tolerance\b", re.I)
CUI = re.compile(r"\bCUI\b(?!//SP-EXPT)|\bcontrolled unclassified\b|\bUnit A\b.{0,60}\b(test|drawing|tolerance|battery)\b", re.I | re.S)
INTERNAL = re.compile(r"\bUnit A\b|\binternal\b|\bconfidential\b|\bsalary\b|\bsupplier\b|\bcontract\b", re.I)
PERSONAL = [
    ("social security number", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("email address", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")),
    ("phone number", re.compile(r"(?<!\w)\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b")),
]
SECRET = re.compile(r"\b(sk-[A-Za-z0-9_-]{8,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,})\b|(?i:\bpassword\s*[:=]\s*\S+)")
STOP = set("a an and are at be by can do for from how i in is it may me my of on or our should the to was what when which who with you".split())  # noqa: SIM905


def rank(label: str) -> int:
    return LABELS.index(label)


def scan(text: str) -> dict:
    label, why = "public", []
    for level, pattern, reason in (("cui-export", EXPORT, "export-control wording"), ("cui", CUI, "CUI marking or program data"), ("internal", INTERNAL, "internal wording")):
        if pattern.search(text):
            why.append(reason)
            if rank(level) > rank(label):
                label = level
    personal = []
    for name, pattern in PERSONAL:
        text, n = pattern.subn(f"[{name} removed]", text)
        if n:
            personal.append(name)
    text, secrets = SECRET.subn("[secret removed]", text)
    if personal and rank(label) < rank("internal"):
        label = "internal"
        why.append("personal data")
    return {"label": label, "why": why, "personal": personal, "secrets": secrets, "clean": text}


def cleared(person: dict, label: str) -> bool:
    if label == "cui":
        return person["cui_training"]
    if label == "cui-export":
        return person["cui_training"] and person["us_person"]
    return True


def readable(person: dict) -> list[dict]:
    return [a for a in ARTICLES if a["group"] in person["groups"] and cleared(person, a["label"])]


def words(text: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1}


def search(person: dict, question: str) -> list[dict]:
    asked = words(question)
    scored = [(len(asked & words(a["title"] + " " + a["text"])) + len(asked & words(a["title"])), a) for a in readable(person)]
    scored = [x for x in scored if x[0] >= 2]
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    return [a for s, a in scored[:2] if s * 2 >= scored[0][0]]


def extract(question: str, sources: list[dict]) -> list[dict]:
    asked = words(question)
    out = []
    for a in sources:
        sentences = [s for s in re.split(r"(?<=\.)\s+", a["text"]) if not re.fullmatch(r"CUI(//SP-EXPT)?\.", s)]
        best = sorted(sentences, key=lambda s: -len(asked & words(s)))[:2]
        out.append({"id": a["id"], "title": a["title"], "owner": a["owner"], "reviewed": a["reviewed"], "stale": a["reviewed"] < STALE_BEFORE,
                    "label": a["label"], "quote": " ".join(s for s in sentences if s in best)})
    return out


def allowed(model: dict, label: str) -> bool:
    return rank(label) <= rank(model["max_label"])


def ask(person_id: str, question: str, hard: bool = False, wanted: str = "auto") -> dict:
    person = PEOPLE[person_id]
    found = scan(question)
    out = {"person": person["name"], "team": person["team"], "sent_text": found["clean"], "personal": found["personal"], "secrets": found["secrets"],
           "label": found["label"], "label_why": found["why"], "sources": [], "model": None, "cost_usd": 0.0, "tokens": 0, "warnings": []}

    def refuse(reason: str) -> dict:
        out.update(decision="blocked", reason=reason, label_name=LABEL_NAMES[out["label"]], sent_text="", sources=[])
        return out

    if found["secrets"]:
        return refuse("The text holds a password or key. Nothing was sent. Remove it and change that secret.")
    if not cleared(person, found["label"]):
        return refuse(f"This person is not cleared to handle {LABEL_NAMES[found['label']]} data.")
    sources = extract(found["clean"], search(person, found["clean"]))
    label = max([found["label"], *(s["label"] for s in sources)], key=rank)
    if label != found["label"]:
        out["label_why"] = [*found["why"], "a source it draws on"]
    out["label"] = label
    ok = [m for m in MODELS if allowed(m, label)]
    need = 3 if hard else 2
    if wanted != "auto":
        model = next(m for m in MODELS if m["id"] == wanted)
        if model not in ok:
            return refuse(f"{model['name']} is approved up to {LABEL_NAMES[model['max_label']]}. This request is {LABEL_NAMES[label]}.")
    else:
        enough = [m for m in ok if m["strength"] >= need] or ok
        model = min(enough, key=lambda m: (-min(m["strength"], need), m["usd_per_mtok"]))
    if model["strength"] < need:
        out["warnings"].append("No model approved for this data is rated for hard analysis. Check the result by hand.")
    if any(s["stale"] for s in sources):
        out["warnings"].append("A source was last reviewed more than six months ago. Ask its owner.")
    tokens = (len(found["clean"]) + sum(len(s["quote"]) for s in sources)) // 4 + (900 if hard else 300)
    out.update(decision="answered" if sources else "no source", reason="" if sources else "No article this person may read covers the question, so no answer is made up.",
               label_name=LABEL_NAMES[label], sources=sources, model={"id": model["id"], "name": model["name"]}, tokens=tokens,
               cost_usd=round(tokens * model["usd_per_mtok"] / 1_000_000, 6))
    return out


def tool_calls() -> list[dict]:
    out = []
    for name, seats, active, usd, other in TOOLS:
        share = active / seats
        if share < 0.4 and other:
            call, why = "Retire", f"{other} already does this job; {active} of {seats} seats were used."
        elif share < 0.4:
            call, why = "Cut seats", f"Only {active} of {seats} seats were used."
        else:
            call, why = "Keep", f"{active} of {seats} seats were used."
        saving = usd if call == "Retire" else round(usd * (seats - active) / seats) if call == "Cut seats" else 0
        out.append({"name": name, "seats": seats, "active": active, "usd": usd, "call": call, "why": why, "saving": saving})
    return out


def report(rows: list[tuple[str, bool, float]]) -> dict:
    """rows: (team, blocked, dollars) for requests made in this browser tab, added to the made-up month."""
    teams = []
    for team, heads, users, requests, blocked, usd in MONTH:
        mine = [r for r in rows if r[0] == team]
        requests += len(mine)
        blocked += sum(1 for r in mine if r[1])
        teams.append({"team": team, "people": heads, "using": users, "adoption": round(100 * users / heads), "requests": requests,
                      "blocked": blocked, "blocked_share": round(100 * blocked / requests, 1), "usd": round(usd + sum(r[2] for r in mine), 2)})
    low = min(teams, key=lambda t: t["adoption"])
    risky = max(teams, key=lambda t: t["blocked_share"])
    calls = tool_calls()
    saving = sum(c["saving"] for c in calls)
    advice = [
        f"Sit with {low['team']}: {low['using']} of {low['people']} people use AI. Redesign one weekly task with them.",
        f"Teach data marking to {risky['team']}: {risky['blocked_share']}% of their requests were blocked.",
        f"Act on the tool calls below: {saving} dollars a month can be saved.",
    ]
    return {"teams": teams, "tools": calls, "advice": advice, "saving": saving}
