"""Search, market map, qualification, funnel and message-test arithmetic."""
import math
from itertools import pairwise

from .boolean import compile_query, term
from .data import FUNNEL, PLAN, POOL, REQS, SOURCES


def group(terms: list[str]) -> str:
    return "(" + " OR ".join(f'"{t}"' if " " in t else t for t in terms) + ")"


def search_strings(req_id: str) -> dict:
    groups = [group(m["terms"]) for m in REQS[req_id]["musts"] if m["terms"]]
    core = " AND ".join(groups[:2])
    words = " ".join(groups[:2])
    return {
        "boolean": core,
        "xray": {
            "profile": f"site:linkedin.com/in {words} -jobs -recruiter",
            "github": f"site:github.com {words} -awesome -course",
            "papers": f"(site:arxiv.org OR site:openreview.net) {words}",
            "community": f"(site:kaggle.com OR site:huggingface.co) {words}",
        },
    }


def meets(person: dict, req_id: str, drop: str = "") -> list[dict]:
    """One row per requirement, with the public trace that proves it."""
    req = REQS[req_id]
    rows = []
    for must in req["musts"]:
        if must["id"] == drop:
            continue
        if must["id"] == "phd":
            rows.append({"label": "PhD", "met": person["phd"],
                         "evidence": "Listed on their profile" if person["phd"] else "", "terms": []})
            continue
        hit = next(((s, text) for s, text in sorted(person["traces"].items(), key=lambda kv: kv[0] == "profile")
                    if any(term(t)(text) for t in must["terms"])), None)
        rows.append({"label": must["label"], "met": bool(hit),
                     "evidence": f"{SOURCES[hit[0]]}: {hit[1]}" if hit else "", "terms": must["terms"]})
    if drop != "years":
        met = person["years"] >= req["min_years"]
        rows.append({"label": f"{req['min_years']}+ years", "met": met,
                     "evidence": f"{person['years']} years", "terms": []})
    return rows


def qualified(req_id: str, drop: str = "", pool: list[dict] = POOL) -> list[dict]:
    return [p for p in pool if all(r["met"] for r in meets(p, req_id, drop))]


def search(req_id: str, query: str, pool: list[dict] = POOL) -> dict:
    match = compile_query(query)
    found: dict[str, set] = {s: {p["id"] for p in pool if s in p["traces"] and match(p["traces"][s])} for s in SOURCES}
    everyone = set().union(*found.values())
    good = {p["id"] for p in qualified(req_id, pool=pool)}
    sources = [{"id": s, "label": label, "matches": len(found[s]), "qualified": len(found[s] & good),
                "only_here": len(found[s] - set().union(*(v for k, v in found.items() if k != s)))}
               for s, label in SOURCES.items()]
    people = sorted((p for p in pool if p["id"] in everyone),
                    key=lambda p: (p["id"] not in good, -len(p["work"]), p["name"]))
    return {"total": len(everyone), "qualified": len(everyone & good), "qualified_in_pool": len(good),
            "beyond_profile": len((everyone - found["profile"]) & good), "sources": sources,
            "people": [{"id": p["id"], "name": p["name"], "headline": p["headline"], "segment": p["segment"],
                        "years": p["years"], "place": p["place"], "qualified": p["id"] in good,
                        "found_in": [SOURCES[s] for s in SOURCES if p["id"] in found[s]],
                        "work": [w["title"] for w in p["work"]]} for p in people[:25]]}


def market_map(req_id: str, pool: list[dict] = POOL) -> dict:
    req = REQS[req_id]
    good = qualified(req_id, pool=pool)
    segments = []
    for name in sorted({p["segment"] for p in pool}):
        here = [p for p in good if p["segment"] == name]
        titles = [w["title"] for p in here for w in p["work"]]
        segments.append({"segment": name, "qualified": len(here),
                         "public_work": sum(bool(p["work"]) for p in here),
                         "building": max(sorted(set(titles)), key=titles.count) if titles else ""})
    segments.sort(key=lambda s: -s["qualified"])
    options = [(m["id"], f"Drop the requirement: {m['label']}") for m in req["musts"]]
    options.append(("years", f"Drop the {req['min_years']}+ years floor"))
    changes = sorted(({"change": label, "qualified": len(qualified(req_id, key, pool))} for key, label in options),
                     key=lambda c: -c["qualified"])
    best = changes[0]
    advice = (f"As written, {len(good)} of {len(pool)} mapped people qualify. {best['change']} and the number is "
              f"{best['qualified']}. Take that to the hiring manager before sending more messages.")
    return {"as_written": len(good), "pool": len(pool), "segments": segments, "changes": changes, "advice": advice}


def funnel(req_id: str) -> dict:
    counts = FUNNEL[req_id]
    names = list(counts)
    stages = [{"stage": names[0], "count": counts[names[0]], "rate": None, "plan": None, "shortfall": 0}]
    for before, name in pairwise(names):
        rate = counts[name] / counts[before]
        stages.append({"stage": name, "count": counts[name], "rate": rate, "plan": PLAN[name],
                       "shortfall": max(0.0, 1 - rate / PLAN[name])})
    worst = max(stages, key=lambda s: s["shortfall"])
    hour = {"Contacted": "Sourced people are waiting. Send the outreach queue.",
            "Replied": "Replies are low. Test a new message before sourcing more people.",
            "Screen passed": "Replies do not pass the screen. Tighten the search and re-check the bar with the manager.",
            "Onsite": "Screens do not reach onsite. Improve the handoff brief with the recruiter."}
    return {"stages": stages,
            "next_hour": hour[worst["stage"]] if worst["shortfall"] else "Every stage is at plan. Widen the map."}


def wilson(replies: int, sent: int, z: float = 1.96) -> tuple[float, float]:
    if not sent:
        return 0.0, 1.0
    p, d = replies / sent, 1 + z * z / sent
    mid = (p + z * z / (2 * sent)) / d
    half = z * math.sqrt(p * (1 - p) / sent + z * z / (4 * sent * sent)) / d
    return max(0.0, mid - half), min(1.0, mid + half)


def message_test(a_sent: int, a_replies: int, b_sent: int, b_replies: int) -> dict:
    arms = []
    for sent, replies in ((a_sent, a_replies), (b_sent, b_replies)):
        low, high = wilson(replies, sent)
        arms.append({"sent": sent, "replies": replies, "rate": replies / sent if sent else 0, "low": low, "high": high})
    a, b = arms
    pooled = (a_replies + b_replies) / (a_sent + b_sent)
    se = math.sqrt(pooled * (1 - pooled) * (1 / a_sent + 1 / b_sent))
    p_value = math.erfc(abs(b["rate"] - a["rate"]) / se / math.sqrt(2)) if se else 1.0
    lead = "B" if b["rate"] > a["rate"] else "A"
    if p_value < 0.05:
        verdict = f"Use message {lead}. A gap this large is unlikely to be luck (p = {p_value:.3f})."
    else:
        verdict = f"Keep testing. The gap could easily be luck (p = {p_value:.2f})."
        gap = abs(b["rate"] - a["rate"])
        if gap:
            need = math.ceil((1.96 + 0.84) ** 2 * (a["rate"] * (1 - a["rate"]) + b["rate"] * (1 - b["rate"])) / gap**2)
            verdict += f" If the gap is real, plan on about {need} sends per message to show it."
    return {"A": a, "B": b, "p_value": p_value, "verdict": verdict}
