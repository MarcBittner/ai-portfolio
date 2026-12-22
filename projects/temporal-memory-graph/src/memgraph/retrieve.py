"""The agent: a planner that picks graph hops, and tools whose every input and output is recorded."""

import re
import time
from datetime import date

from .search import Index, fuse

# Pointer hops come before attribute hops: "the title of the person who owns X" follows owner first.
INTENTS = [
    ("owner", r"\bowns?\b|\bowner\b|\bin charge of\b"),
    ("depends_on", r"\bdepends?\b|\bblocking\b"),
    ("reports_to", r"\breports? to\b|\bmanager of\b|'s manager\b"),
    ("lives_in", r"\blives?\b|\bliving\b|\bbased\b"),
    ("has_title", r"\btitle\b|\brole\b|\bposition\b"),
    ("works_at", r"\bworks? (?:at|for)\b|\bcompany\b|\bemployer\b"),
    ("works_on", r"\bwork(?:s|ing)? on\b"),
    ("has_status", r"\bstatus\b|\bstate of\b|\bhow is\b"),
    ("due_on", r"\bdue\b|\bdeadline\b"),
]
PHRASE = {
    "owner": "owner", "depends_on": "depends on", "reports_to": "reports to", "lives_in": "lives in",
    "has_title": "title", "works_at": "works at", "works_on": "works on", "has_status": "status",
    "due_on": "due", "sibling_of": "sibling of", "friend_of": "friend of",
}


class Trace:
    def __init__(self):
        self.steps: list[dict] = []
        self._at = time.perf_counter()

    def add(self, tool: str, given: str, got: str, ok: bool = True) -> None:
        now = time.perf_counter()
        self.steps.append({"tool": tool, "input": given, "output": got, "ok": ok,
                           "ms": round((now - self._at) * 1000, 2)})
        self._at = now


def link(question: str, names: list[dict]) -> list[dict]:
    """Longest label first, so 'my sister' is not also read as a shorter name inside it."""
    text, found = question.lower(), []
    for row in sorted(names, key=lambda r: -len(r["label"])):
        pattern = rf"(?<!\w){re.escape(row['label'])}(?!\w)"
        if row["name"] != "You" and re.search(pattern, text):
            text = re.sub(pattern, " ", text)
            found.append(row)
    return found


def plan(question: str) -> list[str]:
    return [relation for relation, pattern in INTENTS if re.search(pattern, question.lower())]


def holds(fact: dict, as_of: date) -> bool:
    return fact["valid_from"] <= as_of and (fact["valid_to"] is None or as_of < fact["valid_to"])


def span(fact: dict) -> str:
    return f"{fact['valid_from']} to {fact['valid_to'] or 'now'}"


def walk(start: list[dict], hops: list[str], facts: list[dict], as_of: date, trace: Trace) -> tuple[list[dict], str]:
    """Follow the planned hops from the linked entities. Returns the path, or why it stopped."""
    index: dict[tuple[int, str], list[dict]] = {}
    for f in facts:
        index.setdefault((f["subject_id"], f["relation"]), []).append(f)
    frontier = [(e["id"], e["name"]) for e in start]
    path: list[dict] = []
    for i, relation in enumerate(hops):
        who = ", ".join(name for _, name in frontier)
        all_rows = [f for entity, _ in frontier for f in index.get((entity, relation), [])]
        rows = [f for f in all_rows if holds(f, as_of)]
        given = f"{who} --{PHRASE[relation]}--> ? on {as_of}"
        if not rows:
            if all_rows:
                why = (f"No '{PHRASE[relation]}' fact for {who} held on {as_of}. The memory has: "
                       + "; ".join(f"{f['object']} ({span(f)})" for f in all_rows) + ".")
            else:
                why = f"No note says anything about '{PHRASE[relation]}' for {who}."
            trace.add("walk_graph", given, why, ok=False)
            return path, why
        path += rows
        trace.add("walk_graph", given, "; ".join(f"{f['object']} ({span(f)})" for f in rows))
        if i + 1 < len(hops):
            frontier = [(f["object_id"], f["object"]) for f in rows if f["object_id"] is not None]
            if not frontier:
                why = f"'{rows[0]['object']}' is a value, not something the next step can start from."
                trace.add("walk_graph", given, why, ok=False)
                return path, why
    return path, ""


def sentence(fact: dict) -> str:
    templates = {
        "lives_in": "{s} lives in {o}", "works_at": "{s} works at {o}", "has_title": "{s} is {o}",
        "reports_to": "{s} reports to {o}", "owner": "{o} owns the {s}", "has_status": "The {s} is {o}",
        "due_on": "The {s} is due {o}", "depends_on": "The {s} depends on the {o}",
        "works_on": "{s} is working on the {o}", "sibling_of": "{s} is your sibling", "friend_of": "{s} is your friend",
    }
    return templates[fact["relation"]].format(s=fact["subject"], o=fact["object"]) + f" (since {fact['valid_from']})."


def note_card(note: dict, **extra) -> dict:
    return {"id": note["id"], "said_on": str(note["said_on"]), "source": note["source"], "body": note["body"], **extra}


def ask(question: str, as_of: date, facts: list[dict], notes: dict[int, dict], names: list[dict]) -> dict:
    trace = Trace()
    entities = link(question, names)
    trace.add("link_entities", question, ", ".join(f"{e['label']} = {e['name']}" for e in entities)
              or "nothing in memory is named in the question", bool(entities))
    hops = plan(question)
    trace.add("plan", question, " then ".join(PHRASE[h] for h in hops) or "no relation recognised", bool(hops))

    path: list[dict] = []
    if not entities:
        why = "The question names nobody and nothing the memory had heard of by then."
    elif not hops:
        why = "The planner could not tell which relationship the question asks about."
    else:
        path, why = walk(entities, hops, facts, as_of, trace)

    index = Index({i: n["body"] for i, n in notes.items()})
    bm25, vector = index.bm25(question), index.vector(question)
    trace.add("search_bm25", question, f"{len(bm25)} notes matched")
    trace.add("search_vector", question, f"{len(vector)} notes scored")
    fused = fuse(bm25, vector)
    on_path = {f["note_id"] for f in path}
    reranked = sorted(fused, key=lambda kv: (kv[0] not in on_path, -kv[1]))
    trace.add("fuse_and_rerank", "reciprocal rank fusion, then graph evidence first",
              ", ".join(f"note {i}" for i, _ in reranked[:5]) or "nothing")

    position = {name: {d: p for p, (d, _) in enumerate(r, 1)} for name, r in (("bm25", bm25), ("vector", vector))}
    retrieved = [note_card(notes[i], bm25=position["bm25"].get(i), vector=position["vector"].get(i),
                           evidence=i in on_path) for i, _ in reranked[:5]]

    plain = None
    if vector:
        top = notes[vector[0][0]]
        stale = [f for f in facts if f["note_id"] == top["id"] and f["valid_to"] and f["valid_to"] <= as_of]
        plain = note_card(top, stale=[
            f"{sentence(f)[:-1]}: replaced on {f['valid_to']} by note {f['replaced_by']}: "
            f"\"{notes[f['replaced_by']]['body']}\"" for f in stale])

    answer = None
    if path and not why:
        answer = " ".join(sentence(f) for f in path if f["relation"] == hops[-1])
    trace.add("answer", "facts on the path only", answer or why, answer is not None)
    return {
        "answer": answer,
        "why_not": why or None,
        "path": [{"subject": f["subject"], "relation": PHRASE[f["relation"]], "object": f["object"],
                  "valid": span(f), "note_id": f["note_id"], "note": notes[f["note_id"]]["body"]} for f in path],
        "vector_only": plain,
        "retrieved": retrieved,
        "trace": trace.steps,
    }
