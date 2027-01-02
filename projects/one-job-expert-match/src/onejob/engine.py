"""The decision. A requirement counts only when ONE job of one person meets all of its conditions.

Years may add up across jobs, but only jobs that each meet every other condition, and a month counts once.
A requirement is called open only after the facts of every job were looked up.
"""
import re
from functools import lru_cache

from . import months
from .corpus import corpus
from .graph import Graph, office_ids
from .search import Search, fuse

SHOWN = 3
READ_SHOWN = 2
TOP = 10

ACTION = {
    "mainframe_to_cloud_migration": "led the move off a mainframe",
    "authorization_to_operate": "took a system through a {impact} approval",
    "security_assessment": "did a security assessment",
    "help_desk_operations": "ran a help desk",
    "benefits_data_conversion": "converted benefits records",
    "data_conversion": "converted data",
    "accessibility_testing": "tested for accessibility",
    "disaster_recovery": "did disaster recovery",
    "data_warehouse_build": "built a data warehouse",
    "identity_access_management": "ran identity and access work",
    "devops_pipeline": "ran a release pipeline",
    "cloud_operations": "ran cloud operations",
    "user_training": "trained users",
    "records_management": "managed records",
    "network_operations": "ran network operations",
    "data_analytics": "did data analytics",
}
KIND_LABEL = {
    "mainframe_to_cloud_migration": "mainframe to cloud move", "cobol_rehosting": "COBOL rehosting to cloud",
    "cloud_migration": "cloud move", "authorization_to_operate": "authorization to operate",
    "help_desk_operations": "help desk", "identity_access_management": "identity and access",
    "devops_pipeline": "release pipeline", "benefits_data_conversion": "benefits data conversion",
}
PROOF = {
    "led": r"\bI (personally )?(led|lead|managed|directed|ran|took over)\b"
           r"|\bI was (in charge|responsible|accountable)\b"
           r"|\bI was the (accountable )?manager\b",
    "did": r"\bI (did|performed|tested|carried out)\b",
    "granted": r"\b(was granted|granted|signed the ATO|approved it|Approval was granted)\b",
    "completed": r"\b(completed|finished|turned off|powered down|left the mainframe|all records were converted)\b",
    "impact": r"\b(high|moderate|low)[ -]impact\b|\brated (high|moderate|low)( impact)?\b",
    "users": r"\b\d{1,3}(,\d{3})+\b",
}


@lru_cache(maxsize=1)
def graph() -> Graph:
    return Graph(corpus())


@lru_cache(maxsize=1)
def search() -> Search:
    return Search(corpus().jobs)


def label(kind: str) -> str:
    return KIND_LABEL.get(kind, kind.replace("_", " "))


def limit_month(due_month: str, years: int) -> int:
    return months.index(due_month) - 12 * years


def failures(req: dict, fact: dict, job: dict, sector, due_month: str) -> list[str]:
    """Which conditions this one fact of this one job does not meet."""
    failed = []
    if fact["part"] not in req["parts"]:
        failed.append("part")
    # A lost bid, a refused approval or another firm's work never counts, whatever the requirement says.
    if fact["outcome"] in ("not_granted", "lost", "by_contractor") or (
            req["outcome"] == "granted" and fact["outcome"] != "granted"):
        failed.append("outcome")
    if req["impact"] and fact["impact"] not in req["impact"]:
        failed.append("impact")
    if req["sector"] and sector != req["sector"]:
        failed.append("sector")
    if req["within_years"] and months.index(job["end"]) < limit_month(due_month, req["within_years"]):
        failed.append("age")
    if req["min_users"] and (fact["users"] or 0) < req["min_users"]:
        failed.append("users")
    return failed


def evaluate(req: dict, due_month: str):
    """For each job that has the kind of work: the fact with the fewest unmet conditions. Looks at all jobs."""
    c = corpus()
    best: dict[str, dict] = {}
    for job_id, n, sector in graph().candidates(req["kind"]):
        fact, job = c.facts[job_id][n], c.jobs[job_id]
        failed = failures(req, fact, job, sector, due_month)
        if job_id not in best or len(failed) < len(best[job_id]["failed"]):
            best[job_id] = {"job": job, "fact": fact, "sector": sector, "failed": failed}
    people: dict[str, list[dict]] = {}
    for entry in best.values():
        people.setdefault(entry["job"]["person"], []).append(entry)
    return people


def latest(entries) -> int:
    return max(months.index(e["job"]["end"]) for e in entries)


def qualifying(req: dict, people: dict) -> dict[str, list[dict]]:
    out = {}
    for person, entries in people.items():
        passing = [e for e in entries if not e["failed"]]
        if not passing:
            continue
        if req["min_years"]:
            total = months.union_months(months.months_of(e["job"]["start"], e["job"]["end"]) for e in passing)
            if total < 12 * req["min_years"]:
                continue
        out[person] = sorted(passing, key=lambda e: -months.index(e["job"]["end"]))
    return out


def held_reason(person: str, sol: str, due_month: str) -> str | None:
    """Helped this office write a request not long ago: perhaps this one. Code cannot settle that."""
    c = corpus()
    office = office_ids(c.agencies)[c.header(sol)["office"]]
    for job in (j for j in c.jobs.values() if j["person"] == person):
        drafted = any(f["kind"] == "solicitation_drafting" and f["part"] in ("led", "did", "supported")
                      for f in c.facts.get(job["id"], []))
        recent = months.index(job["end"]) >= limit_month(due_month, 3)
        if drafted and recent and office in graph().above(job["id"]):
            fact = next(f for f in c.facts[job["id"]] if f["kind"] == "solicitation_drafting")
            return (f"From {months.name(job['start'])} to {months.name(job['end'])} helped the "
                    f"{job['office']} write a request for bids. "
                    "If it was this one, asking them could pass on what a bidder should not know. "
                    f"Their words: “{fact['quote']}”")
    return None


def marks(quote: str, req: dict) -> list[list[int]]:
    wanted = [*req["parts"]]
    wanted += [req["outcome"]] if req["outcome"] else []
    wanted += ["impact"] if req["impact"] else []
    wanted += ["users"] if req["min_users"] else []
    spans = sorted(m.span() for key in wanted if key in PROOF for m in re.finditer(PROOF[key], quote, re.I))
    merged: list[list[int]] = []
    for a, b in spans:
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    return merged


def job_view(entry: dict, req: dict) -> dict:
    job, fact = entry["job"], entry["fact"]
    above = [node.split(":", 1)[1] for node in graph().above(job["id"]) if not node.startswith("sector:")]
    end = "now" if job["end"] == "present" else months.name(job["end"])
    return {
        "role": job["role"], "employer": job["employer"],
        "years": f"{months.name(job['start'])} to {end}",
        "chain": [corpus().names[job["person"]], job["role"], *above,
                  f"{entry['sector']} sector", label(fact["kind"])],
        "quote": fact["quote"], "marks": marks(fact["quote"], req),
    }


def person_view(person: str, entries: list[dict], req: dict) -> dict:
    view = {"id": person, "name": corpus().names[person]}
    shown = entries if req["min_years"] else entries[:1]
    view["jobs"] = [job_view(e, req) for e in shown]
    if req["min_years"]:
        total = months.union_months(months.months_of(e["job"]["start"], e["job"]["end"]) for e in entries)
        view["total"] = f"{total} months in all, shared months counted once"
    return view


def lacks(req: dict, entry: dict) -> str:
    fact, job, failed = entry["fact"], entry["job"], entry["failed"]
    impact = f"{fact['impact']}-impact" if fact["impact"] else "formal"
    action = ACTION.get(req["kind"], label(req["kind"])).format(impact=impact)
    said = []
    for what in failed:
        if what == "sector":
            said.append(f"{action}, but for {'an' if entry['sector'][0] in 'aeiou' else 'a'} {entry['sector']} agency")
        elif what == "impact":
            level = f"{fact['impact']} impact" if fact["impact"] else "an impact level that is not stated"
            said.append(f"did it for a {req['sector']} agency, but at {level}" if req["sector"]
                        else f"{action}, but at {level}")
        elif what == "part":
            said.append({"supported": "supported it, did not lead it", "reviewed": "reviewed it, did not do it",
                         "did": "did the work, did not lead it"}.get(fact["part"], "did not lead it"))
        elif what == "outcome":
            said.append({"not_granted": "prepared it, but approval was never given", "lost": "the bid was lost",
                         "by_contractor": "another firm did it"}.get(fact["outcome"],
                                                                      "no result is stated, such as an approval"))
        elif what == "age":
            said.append(f"{action}, but it ended {months.name(job['end'])}, too long ago")
        else:
            users = f"about {fact['users']:,} users" if fact["users"] else "a number of users that is not stated"
            said.append(f"{action}, but for {users}")
    return "; ".join(said)


def nearest(req: dict, people: dict, skip: set) -> list[dict]:
    """Two people closest to meeting it. Those who did it themselves come first, then the recent."""
    misses = []
    for person, entries in people.items():
        if person in skip:
            continue
        passing = [e for e in entries if not e["failed"]]
        if passing:  # only the years are short
            total = months.union_months(months.months_of(e["job"]["start"], e["job"]["end"]) for e in passing)
            text = f"did this work, but for {total} months in all, not {12 * req['min_years']}"
            misses.append(((0, 1, -latest(passing), person), "years", passing[0], text))
            continue
        entry = min(entries, key=lambda e: (len(e["failed"]), bool({"part", "outcome"} & set(e["failed"])),
                                            -months.index(e["job"]["end"])))
        own = bool({"part", "outcome"} & set(entry["failed"]))
        key = (int(own), len(entry["failed"]), -months.index(entry["job"]["end"]), person)
        misses.append((key, ",".join(entry["failed"]), entry, lacks(req, entry)))
    misses.sort(key=lambda m: m[0])
    picked = misses[:1]
    picked += [m for m in misses[1:] if m[1] != picked[0][1]][:1] or misses[1:2]
    return [{"id": m[2]["job"]["person"], "name": corpus().names[m[2]["job"]["person"]], "lacks": m[3],
             "job": job_view(m[2], req)} for m in picked]


def query_of(req: dict) -> str:
    return f"{req['title']}. {req['plain']}. {req['quote']}"


def ranking(query: str) -> dict[str, list[str]]:
    s = search()
    by_words, by_meaning = s.keywords(query), s.meaning(query)
    return {"keywords": by_words, "meaning": by_meaning, "both": fuse(by_words, by_meaning)}


def read_yourself(req: dict, people: dict, named: set) -> list[dict]:
    """Jobs high in the search order with no fact of this kind: neither counted nor lost."""
    c, out, seen = corpus(), [], set(named) | set(people)
    terms = set(re.findall(r"\w{4,}", req["plain"].lower()))
    for job_id in ranking(query_of(req))["both"][:TOP]:
        job = c.jobs[job_id]
        if job["person"] in seen:
            continue
        seen.add(job["person"])
        parts = re.split(r"(?<=[.!?])\s+", job["text"])
        best = max(parts, key=lambda s: len(terms & set(re.findall(r"\w{4,}", s.lower()))))
        out.append({"id": job["person"], "name": c.names[job["person"]], "role": job["role"],
                    "office": job["office"], "sentence": best})
        if len(out) == READ_SHOWN:
            break
    return out


def decide(req: dict, sol: str) -> dict:
    due = corpus().header(sol)["due_month"]
    people = evaluate(req, due)
    ok = qualifying(req, people)
    held = {p: reason for p in ok if (reason := held_reason(p, sol, due))}
    order = sorted((p for p in ok if p not in held), key=lambda p: (-latest(ok[p]), corpus().names[p]))
    views = [person_view(p, ok[p], req) for p in order]
    held_views = [{**person_view(p, ok[p], req), "reason": held[p]} for p in sorted(held)]
    return {
        "number": req["number"], "title": req["title"], "plain": req["plain"], "section": req["section"],
        "quote": req["quote"], "covered": bool(order), "experts": views[:SHOWN], "all_experts": views,
        "held": held_views, "nearest": [] if order else nearest(req, people, set(held)),
        "read_yourself": read_yourself(req, people, set(order) | set(held)),
    }


def headline(results: list[dict]) -> str:
    total, open_ones = len(results), [str(r["number"]) for r in results if not r["covered"]]
    line = f"{total - len(open_ones)} of {total} requirements covered."
    if not open_ones:
        return line
    which = (f"number {open_ones[0]}" if len(open_ones) == 1
             else f"numbers {', '.join(open_ones[:-1])} and {open_ones[-1]}")
    return f"{line} Nobody has done {which}."


def run(sol: str = "s1", amendment: int = 0) -> dict:
    c = corpus()
    base = {r["number"]: r for r in c.requirements(sol, 0)}
    results = []
    for req in c.requirements(sol, amendment):
        result = decide(req, sol)
        old = base.get(req["number"])
        change = c.change(sol, amendment)
        result["changed"] = change if change and old and old["quote"] != req["quote"] else None
        results.append(result)
    return {"headline": headline(results), "requirements": results, "looked_through": len(c.jobs),
            "amendment": amendment}
