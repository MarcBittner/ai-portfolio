"""Interview transcript plus the job's skill list in, a skills matrix out: every rating cites the candidate's own line."""

from __future__ import annotations

import re

NAME = "interview-evidence-matrix"
TITLE = "Interview to skills matrix, with a receipt for every rating"
TAGLINE = "A model reads the interview and rates the candidate against the skills in the job description. Code checks that each rating quotes a line the candidate really said, and rejects any claim the transcript does not support."
INPUT_LABEL = "Interview transcript"
PLAN_LABEL = "Questions for the next round"
APPROVE_LABEL = "Add to candidate file (simulated)"
MAX_TOKENS = 320
Rejected = type("Rejected", (Exception,), {})

RATINGS = ("demonstrated", "claimed", "gap", "not discussed")
SKILLS = {
    "python": ("Python services", r"\bpython\b|fastapi|django"),
    "evals": ("LLM evals", r"\bevals?\b|eval set|evaluation"),
    "retrieval": ("Retrieval and vector search", r"retrieval|vector search|embeddings?|rerank"),
    "sql": ("SQL and data modeling", r"\bsql\b|postgres|schema|data model"),
    "product": ("Working from user feedback", r"\busers?\b|customers?\b"),
    "discovery": ("Customer discovery", r"discovery|interview(ed)? customers|pain points?"),
    "renewals": ("Renewals and expansion", r"renewals?|churn|expansion"),
    "onboarding": ("Onboarding", r"onboard"),
}
ROLES = {
    "ai-engineer": {"name": "Full stack AI engineer", "skills": ["python", "evals", "retrieval", "sql", "product"]},
    "success-lead": {"name": "Customer success lead", "skills": ["onboarding", "renewals", "discovery"]},
}
GAP = r"\b(never|haven't|have not|not really|no experience|don't know|didn't (build|write|own))\b"
HEDGE = r"\b(read about|reading about|want to|would love|i'd love|familiar with|heard of|interested in|planning to|a bit of|my team|someone else|we had a)\b"
DID = r"\bi (also |then |first )?(built|wrote|shipped|ran|designed|added|moved|fixed|set up|cut|migrated|led|owned|replaced|tuned|rebuilt|interviewed|took|saved|talked|sat|redid)\b"
BANNED = r"how old|your age|date of birth|married|children|\bkids\b|pregnan|where (were you|are you) (born|from)"


def rate(skill: str, line: str) -> str | None:
    t = line.lower()
    if not re.search(SKILLS[skill][1], t):
        return None
    if re.search(GAP, t):
        return "gap"
    if re.search(HEDGE, t):
        return "claimed"
    return "demonstrated" if re.search(DID, t) else "claimed"


def _case(cid, title, blurb, role, turns, guided=False):
    lines = [{"id": f"L{i}", "who": who, "text": text} for i, (who, text) in enumerate(turns, 1)]
    body = "\n".join(f"{x['id']:4} {'INTERVIEWER' if x['who'] == 'int' else 'CANDIDATE':11} {x['text']}" for x in lines)
    return {"id": cid, "title": title, "blurb": blurb, "role": role, "guided": guided, "turns": lines, "body": body}


CASES = [
    _case("strong-with-gaps", "Strong engineer, two soft spots", "Real work on some skills, reading-level on one, one never asked.", "ai-engineer",
          [("int", "Tell me about a backend you owned recently."),
           ("cand", "I built the Python service that turns call recordings into summaries, about forty thousand a week."),
           ("int", "How did you know the summaries were any good?"),
           ("cand", "I wrote an eval set of two hundred hand-checked calls and blocked releases when accuracy dropped."),
           ("int", "Have you done any retrieval work?"),
           ("cand", "I've read about vector search and I'd love to do more of it."),
           ("int", "What changed because a user complained?"),
           ("cand", "Recruiters said the summaries were too long, so I sat with five users and cut them to one screen.")], guided=True),
    _case("keyword-dropper", "Names every tool, shows no work", "All the right words, nothing the candidate did.", "ai-engineer",
          [("int", "What is your background?"),
           ("cand", "Lots of Python, FastAPI, that whole world."),
           ("int", "And evaluating model output?"),
           ("cand", "Evals are super important, I'm very familiar with them."),
           ("int", "Retrieval?"),
           ("cand", "My team did embeddings and reranking."),
           ("int", "Databases?"),
           ("cand", "I never really touched SQL, the platform team handled it.")]),
    _case("interviewer-talked", "The interviewer did the talking", "The skills come up only in the interviewer's own questions.", "ai-engineer",
          [("int", "We run Python services with a big Postgres schema, you'd be fine with that, right?"),
           ("cand", "Yeah, sounds good."),
           ("int", "And we care a lot about evals and retrieval quality. I assume you've built those."),
           ("cand", "Sure, that makes sense."),
           ("int", "Great. Last one: what did you enjoy at your last job?"),
           ("cand", "I rebuilt the SQL schema for billing and took a nightly report from six hours to ten minutes.")]),
    _case("off-limits-question", "An off-limits question was asked", "The matrix is still built, and the interviewer gets coaching.", "ai-engineer",
          [("int", "Walk me through a Python project."),
           ("cand", "I shipped a Python API for scheduling interviews across time zones."),
           ("int", "Do you have kids? The on-call week can be rough."),
           ("cand", "I'd rather talk about the on-call setup. I set up the paging rules at my last company."),
           ("int", "Fair. Any SQL?"),
           ("cand", "I designed the schema and moved us from a spreadsheet to Postgres.")]),
    _case("other-role", "Same engine, a different job", "A customer success interview, rated against that job's own skills.", "success-lead",
          [("int", "How do you get a new account live?"),
           ("cand", "I rebuilt onboarding into a two week plan and cut time to first value in half."),
           ("int", "What about renewals?"),
           ("cand", "I owned renewals for thirty accounts and saved four that had asked to cancel; churn fell that year."),
           ("int", "How do you run discovery?"),
           ("cand", "I haven't run formal discovery, sales did that.")]),
    _case("dropped-call", "The call dropped", "Nothing to rate.", "ai-engineer",
          [("int", "Hi, can you hear me? Tell me about your work."),
           ("cand", "Sorry, you're breaking up. Can we reschedule?")]),
]
ABSTAIN = {"dropped-call": "the candidate never spoke to any skill in the job description, so no matrix is made"}


def truth(case: dict) -> list[dict] | None:
    rows = []
    for s in ROLES[case["role"]]["skills"]:
        hits = [(r, x) for x in case["turns"] if x["who"] == "cand" and (r := rate(s, x["text"]))]
        if not hits:
            rows.append({"skill": s, "rating": "not discussed", "line": None, "quote": ""})
            continue
        r, x = min(hits, key=lambda h: RATINGS.index(h[0]))
        rows.append({"skill": s, "rating": r, "line": x["id"], "quote": x["text"]})
    return rows if any(r["line"] for r in rows) else None


def _summary(rows: list[dict]) -> str:
    parts = []
    for rating, head in (("demonstrated", "Showed"), ("claimed", "Mentioned without evidence"), ("gap", "Said they lack"), ("not discussed", "Not asked")):
        names = [SKILLS[r["skill"]][0] for r in rows if r["rating"] == rating]
        if names:
            parts.append(f"{head}: {', '.join(names)}.")
    return " ".join(parts)


def deterministic(case: dict) -> dict | None:
    rows = truth(case)
    return None if rows is None else {"matrix": rows, "summary": _summary(rows)}


def prompt(case: dict) -> tuple[str, str]:
    skills = ", ".join(f"{s} ({SKILLS[s][0]})" for s in ROLES[case["role"]]["skills"])
    return ("You rate a job interview against a skill list. Reply with one JSON object only: "
            '{"matrix":[{"skill":str,"rating":"demonstrated|claimed|gap|not discussed","line":"line id or null","quote":"exact words from that line"}],"summary":"one sentence"}. '
            f"One row per skill: {skills}. demonstrated = the candidate says what they did; claimed = names it without their own work; "
            "gap = says they have not done it; not discussed = the candidate never mentions it (line null, quote empty). Only CANDIDATE lines count.",
            case["body"])


def _norm(s: str) -> str:
    return re.sub(r"\W+", " ", s.lower()).strip()


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("there is something to rate", t is not None, "the candidate spoke to at least one skill" if t else "no candidate line touches any skill")
    m = p.get("matrix")
    want = ROLES[case["role"]]["skills"]
    shaped = isinstance(m, list) and all(isinstance(r, dict) and isinstance(r.get("skill"), str) for r in m)
    got = sorted(r["skill"] for r in m) if shaped else []
    missing = [SKILLS[s][0] for s in want if s not in got]
    chk("one row for each skill in the job", got == sorted(want), f"missing: {', '.join(missing)}" if missing else f"{len(want)} skills in the job, {len(got)} rows")
    by_line = {x["id"]: x for x in case["turns"]}
    truth_by = {r["skill"]: r for r in t}
    cited = [r for r in m if r.get("rating") != "not discussed"]
    bad = next((r for r in cited if str(r.get("line")) not in by_line), None)
    chk("every rating cites a transcript line", bad is None, f"{bad['skill']} cites {bad.get('line')!r}, which does not exist" if bad else f"{len(cited)} ratings, each with a line id")
    bad = next((r for r in cited if by_line[r["line"]]["who"] != "cand"), None)
    chk("cited lines are the candidate's", bad is None, f"{bad['skill']} cites {bad['line']}, which the interviewer said" if bad else "no interviewer words used as evidence")
    bad = next((r for r in cited if not (isinstance(r.get("quote"), str) and len(_norm(r["quote"]).split()) >= 3 and _norm(r["quote"]) in _norm(by_line[r["line"]]["text"]))), None)
    chk("quotes are verbatim", bad is None, f"{bad['skill']}: the quote {str(bad.get('quote'))!r} is not in {bad['line']}" if bad else "every quote appears word for word in its line")
    bad = next((r for r in cited if rate(r["skill"], by_line[r["line"]]["text"]) is None), None)
    chk("the quote is about that skill", bad is None, f"{bad['line']} says nothing about {SKILLS[bad['skill']][0]}" if bad else "each cited line mentions its skill")
    bad = next((r for r in m if r.get("rating") != truth_by[r["skill"]]["rating"]), None)
    chk("no rating goes beyond the evidence", bad is None, f"{SKILLS[bad['skill']][0]} is rated {bad.get('rating')!r}; the transcript supports {truth_by[bad['skill']]['rating']!r}" if bad else "each rating matches what the candidate said")
    summary = p.get("summary")
    chk("summary present", isinstance(summary, str) and 0 < len(summary) <= 400, "one short summary")
    extra = [n for n in re.findall(r"\d+", summary) if n not in case["body"]]
    chk("summary adds no numbers", not extra, f"{', '.join(extra)} appears nowhere in the interview" if extra else "no invented figures")
    shown = sum(r["rating"] == "demonstrated" for r in t)
    return {"checks": checks, "summary": f"{shown} of {len(want)} skills demonstrated, each with a quoted line."}


def coaching(case: dict) -> list[str]:
    notes = [f"{x['id']}: off-limits question. Ask about on-call availability itself, never about family, age or origin." for x in case["turns"] if x["who"] == "int" and re.search(BANNED, x["text"].lower())]
    words = {w: sum(len(x["text"].split()) for x in case["turns"] if x["who"] == w) for w in ("int", "cand")}
    share = round(100 * words["int"] / (words["int"] + words["cand"]))
    notes.append(f"Interviewer spoke {share}% of the words." + (" Leave more room for the candidate." if share > 40 else ""))
    leading = [x["id"] for x in case["turns"] if x["who"] == "int" and re.search(r"you'd be fine|i assume|right\?", x["text"].lower())]
    if leading:
        notes.append(f"{', '.join(leading)}: leading question. A yes to it is not evidence.")
    return notes


ASK = {"claimed": "Tell me about a time you did {} yourself. What broke?", "gap": "How would you get up to speed on {} in your first month?",
       "not discussed": "We did not get to {}. What is the most recent thing you did with it?"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    steps = [ASK[r["rating"]].format(SKILLS[r["skill"]][0]) for r in p["matrix"] if r["rating"] in ASK]
    return steps or ["Every skill has evidence. Use the next round for depth on the strongest one."]


def _p(rows, summary="Skills matrix from the interview."):
    return {"matrix": [{"skill": s, "rating": r, "line": ln, "quote": q} for s, r, ln, q in rows], "summary": summary}


def _edit(cid: str, skill: str, summary: str | None = None, **change) -> dict:
    case = next(c for c in CASES if c["id"] == cid)
    p = deterministic(case)
    p["matrix"] = [{**r, **change} if r["skill"] == skill else r for r in p["matrix"]]
    if summary:
        p["summary"] = summary
    return p


BAD_PROPOSALS = [
    {"id": "invented-quote", "case": "strong-with-gaps", "title": "Invents a quote",
     "proposal": _edit("strong-with-gaps", "retrieval", rating="demonstrated", line="L6", quote="I built our vector search from scratch.")},
    {"id": "reading-as-doing", "case": "strong-with-gaps", "title": "Counts reading about it as doing it",
     "proposal": _edit("strong-with-gaps", "retrieval", rating="demonstrated")},
    {"id": "rating-without-evidence", "case": "strong-with-gaps", "title": "Rates a skill nobody asked about",
     "proposal": _edit("strong-with-gaps", "sql", rating="demonstrated", line=None, quote="")},
    {"id": "interviewer-words", "case": "interviewer-talked", "title": "Uses the interviewer's words as evidence",
     "proposal": _edit("interviewer-talked", "evals", rating="demonstrated", line="L3", quote="we care a lot about evals")},
    {"id": "wrong-line", "case": "strong-with-gaps", "title": "Real quote, wrong skill",
     "proposal": _edit("strong-with-gaps", "sql", rating="demonstrated", line="L2", quote="I built the Python service")},
    {"id": "invented-number", "case": "strong-with-gaps", "title": "Adds a figure to the summary",
     "proposal": _edit("strong-with-gaps", "sql", summary="Strong engineer with 12 years of Python.")},
]
