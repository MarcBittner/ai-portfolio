"""Decides what an assistant gets: verified steps, one question, or an honest no. No model decides here."""
from collections import Counter
from itertools import product
from math import log2
from typing import Literal

from pydantic import BaseModel

from . import tuned
from .answers import parse
from .models import AppMap
from .store import Store

UNKNOWN = "unknown"
TOPIC = "topic"
MAX_QUESTIONS = 2


class Evidence(BaseModel):
    answer: str
    version: int
    build: str
    map_hash: str
    replayed_at: str
    approved_by: str
    approved_at: str
    approved_for: str
    wording: str
    replayed_for: list[dict[str, str]]


class Choice(BaseModel):
    value: str
    label: str


class Question(BaseModel):
    fact: str
    text: str
    choices: list[Choice]


class Reply(BaseModel):
    status: Literal["steps", "question", "no_verified_answer", "handed_to_person"]
    build: str
    message: str
    title: str | None = None
    steps: list[str] = []
    evidence: Evidence | None = None
    question: Question | None = None
    conversation_id: str | None = None
    questions_asked: int = 0
    candidates: list[dict] = []
    picked_by: str = "text search"


def candidates(store: Store, question: str, build: str) -> list[dict]:
    """Text hits, plus answers tied to a hit in the map by the same goal or a shared screen."""
    with store.read() as c:
        hits = store.text_search(c, question)
        links: dict[str, dict] = {}
        for v in store.versions(c):
            links[v["answer"]] = {"goal": str(v["parsed"].goal), "title": v["parsed"].title, "screens": set()}
        for e in store.evidence(c, build):
            if e["outcome"] == "reached":
                links[e["answer"]]["screens"] |= set(e["screens"])
    out = []
    for i, x in links.items():
        score, why = hits.get(i, 0.0), "text" if i in hits else ""
        for j, s in hits.items():
            if j == i or j not in links:
                continue
            tie = (tuned.SAME_GOAL, "same goal") if x["goal"] == links[j]["goal"] else (
                tuned.SHARED_SCREEN, "shared screen") if x["screens"] & links[j]["screens"] else (0, "")
            if tie[0] * s > score:
                score, why = tie[0] * s, f"{tie[1]} as {j}"
        if score > 0:
            out.append({"answer": i, "title": x["title"], "goal": x["goal"], "score": round(score, 3), "why": why})
    return sorted(out, key=lambda x: (-x["score"], x["answer"]))


def customers(m: AppMap, known: dict[str, str]) -> list[dict[str, str]]:
    """Every kind of customer who fits what is known, over the facts this build depends on."""
    names = m.used_facts()
    return [dict(zip(names, v, strict=True))
            for v in product(*([known[n]] if known.get(n, UNKNOWN) != UNKNOWN else m.facts[n].values for n in names))]


def decide(store: Store, build: str, ranked: list[dict], facts: dict[str, str], asked: list[str],
           topic: str | None) -> Reply:
    def no(message: str) -> Reply:
        return Reply(status="no_verified_answer", build=build, message=f"No verified answer for this build. {message}")

    with store.read() as c:
        try:
            m = store.map(c, build)
        except KeyError:
            return no(f"Build {build} is not in the library. It holds {', '.join(b['build'] for b in store.builds(c))}.")
        evidence = store.evidence(c, build)
    if not ranked or ranked[0]["score"] < tuned.FLOOR:
        return no("Nothing in the library is close enough to this question.")
    close = [x for x in ranked[:5] if x["score"] >= tuned.MARGIN * ranked[0]["score"]]
    if topic:
        close = [x for x in close if x["answer"] == topic] or close
    proof: dict[str, list[dict]] = {}
    current = m.digest()
    for e in evidence:
        if e["outcome"] == "reached" and e["map_hash"] == current:
            proof.setdefault(e["answer"], []).append(e)

    def served(answer: str, who: dict[str, str]) -> dict | None:
        """The newest approved version that a replay brought to its goal on this build for this customer."""
        return next((e for e in proof.get(answer, []) if e["facts"].items() <= who.items()), None)

    def outcome(who: dict[str, str]) -> tuple[str, ...]:
        """What this customer could mean. An answer that works for nobody still counts as a possible meaning,
        so that a broken best match is refused and not replaced by the next one in the list."""
        by_goal: dict[str, str] = {}
        for x in close:
            if served(x["answer"], who):
                if by_goal.get(x["goal"], "-").startswith("-"):
                    by_goal[x["goal"]] = x["answer"]
            elif x["answer"] not in proof:
                by_goal.setdefault(x["goal"], "-" + x["answer"])
        return tuple(by_goal.values())

    results = [(who, outcome(who)) for who in customers(m, facts)]
    distinct = {r for _, r in results}
    question = None
    if len(distinct) == 1:
        only = next(iter(distinct))
        if not only:
            best = close[0]
            return no(f"“{best['title']}” does not reach its goal for this customer "
                      f"({', '.join(f'{k} {v}' for k, v in facts.items() if v != UNKNOWN)}).")
        if len(only) == 1 and only[0].startswith("-"):
            title = next(x["title"] for x in close if x["answer"] == only[0][1:])
            return no(f"“{title}” is the closest match, but it no longer reaches its goal on {build} and nobody has "
                      "approved a repair that does.")
        if len(only) == 1:
            passed = [[e for e in proof[only[0]] if e["facts"].items() <= who.items()] for who, _ in results]
            shared = set.intersection(*({e["version"] for e in p} for p in passed))
            if shared:
                return steps(only[0], [e for p in passed for e in p if e["version"] == max(shared)], build)
            # Each customer has steps, but not the same ones, so the facts still matter.
            question = best_question(m, [(who, (str(p[0]["version"]),)) for (who, _), p in
                                         zip(results, passed, strict=True)], asked)
        elif TOPIC not in asked:
            titles = {x["answer"]: x["title"] for x in close}
            question = Question(fact=TOPIC, text="Which of these does the customer want?",
                                choices=[Choice(value=i.lstrip("-"), label=titles[i.lstrip("-")]) for i in only])
    else:
        question = best_question(m, results, asked)
    if question is None or len(asked) >= MAX_QUESTIONS:
        return Reply(status="handed_to_person", build=build,
                     message="Handed to a person. The questions asked did not settle which answer fits.")
    return Reply(status="question", build=build, message=question.text, question=question)


def best_question(m: AppMap, results: list[tuple[dict, tuple]], asked: list[str]) -> Question | None:
    """The fact whose answer leaves the least doubt, measured on what the replays returned."""
    def doubt(rows: list[tuple]) -> float:
        counts = Counter(rows).values()
        return -sum(n / len(rows) * log2(n / len(rows)) for n in counts)

    def left(fact: str) -> float:
        groups: dict[str, list] = {}
        for who, r in results:
            groups.setdefault(who[fact], []).append(r)
        return sum(len(g) / len(results) * doubt(g) for g in groups.values())
    free = [f for f in m.used_facts() if f not in asked and len({w[f] for w, _ in results}) > 1]
    if not free:
        return None
    fact = min(free, key=left)
    if left(fact) >= doubt([r for _, r in results]) - 1e-9:
        return None
    return Question(fact=fact, text=m.facts[fact].question,
                    choices=[Choice(value=v, label=v) for v in m.facts[fact].values])


def steps(answer: str, proofs: list[dict], build: str) -> Reply:
    e = proofs[0]
    a = parse(e["text"])
    return Reply(
        status="steps", build=build, message=f"Verified on build {build}.", title=a.title,
        steps=list(dict.fromkeys(s.text for s in a.steps)),
        evidence=Evidence(answer=answer, version=e["version"], build=build, map_hash=e["map_hash"],
                          replayed_at=e["replayed_at"], approved_by=e["approved_by"], approved_at=e["approved_at"],
                          approved_for=e["approved_for"], wording=e["written_by"],
                          replayed_for=list({str(p["facts"]): p["facts"] for p in proofs}.values())))
