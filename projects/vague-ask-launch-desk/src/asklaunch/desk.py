"""One desk: an ask, past requests, answers, launched versions and the requests they decided.

A desk is nothing but its list of events. `apply` is the only way to change it, so a server that forgot a desk can
rebuild it from the events the browser kept.
"""
import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from . import reader
from .engine import (
    OUTCOMES,
    Contradiction,
    Draft,
    Reading,
    assess,
    choices,
    closure,
    settled_by_past,
    unwritten,
)
from .requests import FIELDS, BadRequest, add_facts, clean, describe, key_of, number, read_csv, write_csv

DATA = Path(__file__).parent / "data"
SAMPLE_ASK = " ".join((DATA / "ask.txt").read_text().split())
SAMPLE_PAST = (DATA / "past_requests.csv").read_text()
SAMPLE_NEXT = (DATA / "next_requests.csv").read_text()
MAX_LIVE = 200


class Conflict(ValueError):
    """The event is well formed, but not possible in the present state."""


@dataclass
class Desk:
    ask: str
    spec: dict
    draft: Draft
    past: list[dict]
    sample: bool = True
    source: dict[str, str] = field(default_factory=dict)  # question: "past" or "you"
    versions: list[dict] = field(default_factory=list)
    live: list[dict] = field(default_factory=list)


def draft_of(spec: dict) -> Draft:
    return Draft([dict(r) for r in spec["rules"]], dict(spec["conditions"]), spec["rest"])


def sample_reading() -> dict:
    return reader.check(SAMPLE_ASK, reader.by_word_list(SAMPLE_ASK)) | {
        "by": "word list", "reader": "word list", "why": "the sample opens with the built-in word list"}


def new_desk() -> Desk:
    spec = sample_reading()
    return Desk(SAMPLE_ASK, spec, draft_of(spec), read_csv(SAMPLE_PAST))


def tidy(text) -> str:
    """One space between words, and line ends kept because a line can be a sentence."""
    ask = "\n".join(" ".join(x.split()) for x in str(text or "").splitlines() if x.strip())
    if not ask or len(ask) > reader.MAX_ASK:
        raise BadRequest(f"The ask must have 1 to {reader.MAX_ASK:,} characters")
    return ask


def prepare(desk: Desk, event: dict, visitor: str = "") -> dict:
    """Fills in what must not be worked out twice: a model's reading, and answers taken from past decisions."""
    if event.get("kind") == "ask":
        ask = tidy(event.get("text"))
        try:
            return {"kind": "ask", "text": ask, "spec": reader.read(ask, visitor)}
        except reader.Unreadable as e:
            raise BadRequest(f"The ask cannot be used: {e}.") from None
    if event.get("kind") == "take_past":
        return {"kind": "take_past", "answers": settled_by_past(desk.draft, pool(desk))[0]}
    return event


def checked_spec(ask: str, spec: dict) -> dict:
    """A kept reading comes back from a browser, so it passes the same check as a model's."""
    try:
        found = [{"quote": r["quote"], "outcome": r["outcome"],
                  "when": [{"word": spec["conditions"][c]["word"],
                            "options": [o["tests"] for o in spec["conditions"][c]["options"]]} for c in r["when"]]}
                 for r in spec["rules"]]
        again = reader.check(ask, found + [dict(n) for n in spec["notes"]])
        return again | {k: str(spec[k])[:300] for k in ("by", "reader", "why")}
    except (KeyError, TypeError, AttributeError) as e:
        raise BadRequest("The kept reading of the ask is damaged") from e
    except reader.Unreadable as e:
        raise BadRequest(f"The kept reading of the ask cannot be used: {e}") from None


def pool(desk: Desk) -> list[dict]:
    """Requests that questions are judged by: the past ones, and new ones that needed a person."""
    return desk.past + [x["row"] for x in desk.live if x["who"] != "rule"]


def set_answer(desk: Desk, question: str, key, source: str) -> None:
    d = desk.draft
    parts = question.split(":") if isinstance(question, str) else []
    known = parts and (question in d.conditions or (question == "rest" and not desk.spec["rest"]) or (
        len(parts) == 3 and parts[0] == "order" and parts[1] < parts[2]
        and {parts[1], parts[2]} <= {r["id"] for r in d.rules}))
    if not known:
        raise BadRequest("There is no such question")
    if key is None:
        if parts[0] == "order":
            d.order -= {(parts[1], parts[2]), (parts[2], parts[1])}
        elif question == "rest":
            d.rest = None
        else:
            d.answers.pop(question, None)
        desk.source.pop(question, None)
        return
    if key not in choices(d, question):
        raise BadRequest("That is not one of the answers")
    try:
        desk.draft = d.with_answer(question, key)
    except Contradiction as e:
        raise Conflict(str(e)) from None
    desk.source[question] = source


def judge(reading: Reading, row: dict) -> dict:
    possible = sorted(reading.possible(row), key=list(OUTCOMES).index)
    return {"possible": possible, "outcome": possible[0] if len(possible) == 1 else None,
            "who": "rule" if len(possible) == 1 else None, "because": reading.deciding(row),
            "questions": sorted(reading.matters(row)) if len(possible) > 1 else []}


def receive(desk: Desk, raw: dict) -> None:
    if not desk.versions:
        raise Conflict("Nothing is launched yet, so there is nothing to answer a new request")
    row = clean(raw)
    row["decided"] = ""
    if old := next((x for x in desk.live if x["row"]["id"].lower() == row["id"].lower()), None):
        if all(old["row"][k] == v for k, v in row.items() if k != "decided"):
            return  # the same request sent twice is answered once
        raise Conflict(f'{row["id"]} came in before with other details. Use a new id.')
    if any(r["id"].lower() == row["id"].lower() for r in desk.past):
        raise Conflict(f'{row["id"]} is the id of a past request. Use a new id.')
    if len(desk.live) >= MAX_LIVE:
        raise Conflict(f"This desk takes {MAX_LIVE} new requests. Reset it to go on.")
    row = add_facts(row, desk.past + [x["row"] for x in desk.live])
    now = desk.versions[-1]
    desk.live.append({"row": row, "version": now["n"], "would_now": None} | judge(Reading(now["draft"]), row))


def launch(desk: Desk) -> None:
    if desk.versions and desk.versions[-1]["draft"] == desk.draft:
        raise Conflict("Nothing has changed since the last launch")
    n = len(desk.versions) + 1
    reading, released, differ = Reading(desk.draft), [], []
    for x in desk.live:
        found = judge(reading, x["row"])
        if not x["who"]:
            x |= found | {"version": n}
            if x["who"]:
                released.append(x["row"]["id"])
        else:
            # What went out stays. The list tells a person which ones to look at again.
            x["would_now"] = None if found["possible"] == [x["outcome"]] else found["possible"]
            if x["would_now"]:
                differ.append(x["row"]["id"])
    desk.versions.append({"n": n, "draft": desk.draft.copy(), "released": released, "differ": differ,
                          "held_past": sum(len(reading.possible(r)) > 1 for r in desk.past)})


def add_option(desk: Desk, question, value) -> None:
    """The reader's own number for a vague word, put where the offered answers have theirs."""
    c = desk.draft.conditions.get(question) if isinstance(question, str) else None
    if not c or len(c["options"]) < 2:
        raise BadRequest("This question takes no number")
    value = number(value, "The number")
    shapes = {(t[0], t[1]) for o in c["options"] if len(o["tests"]) == 1 for t in o["tests"]
              if FIELDS[t[0]] in ("money", "days") or t[0] == "customer_months"}
    options = list(c["options"])
    for name, op in sorted(shapes):
        tests = [[name, op, value]]
        if key_of(tests) not in {o["key"] for o in options}:
            options.append({"key": key_of(tests), "tests": tests, "label": describe(tests)})
    if len(options) == len(c["options"]):
        raise Conflict("That answer is already there" if shapes else "This question takes no number")
    if len(options) > 12:
        raise Conflict("That is enough answers for one question")
    desk.draft = desk.draft.copy()
    desk.draft.conditions[question] = {"word": c["word"], "options": options}


def add_rule(desk: Desk, name, value, outcome) -> None:
    if name not in ("item", "plan") or value not in FIELDS[name] or outcome not in list(OUTCOMES):
        raise BadRequest("There is no such rule to add")
    rid = f"x-{name}-{value}".replace(" ", "_")
    if any(r["id"] == rid for r in desk.draft.rules):
        raise Conflict("That rule is already added")
    d = desk.draft.copy()
    others = [r["id"] for r in d.rules]
    what = f"{value} requests" if name == "item" else f"{value} accounts"
    quote = f"{what.capitalize()}: {OUTCOMES[outcome].lower()}."
    d.conditions[rid] = {"word": value, "options": [{"key": "only", "tests": [[name, "==", value]], "label": value}]}
    d.rules.append({"id": rid, "quote": quote, "outcome": outcome, "when": [rid], "added": True})
    d.order |= {(rid, o) for o in others}  # past decisions show it winning over the written sentences
    desk.draft = d


def remove_rule(desk: Desk, rid) -> None:
    if not any(r["id"] == rid and r.get("added") for r in desk.draft.rules):
        raise BadRequest("There is no such added rule")
    d = desk.draft.copy()
    d.rules = [r for r in d.rules if r["id"] != rid]
    d.conditions.pop(rid)
    d.order = {p for p in d.order if rid not in p}
    desk.draft = d


def apply(desk: Desk, event: dict) -> Desk:
    try:
        json.dumps(event, ensure_ascii=False, allow_nan=False).encode()
    except ValueError:
        raise BadRequest("This holds a character or a number that cannot be stored") from None
    kind = event.get("kind")
    if kind == "ask":
        ask = tidy(event.get("text"))
        desk.ask, desk.spec = ask, checked_spec(ask, event.get("spec"))
        desk.draft, desk.source = draft_of(desk.spec), {}
    elif kind == "past":
        rows = read_csv(str(event.get("csv") or ""))
        # New past requests start a new comparison; what was launched on the old ones goes with them.
        desk.past, desk.sample, desk.versions, desk.live = rows, False, [], []
    elif kind == "answer":
        set_answer(desk, event.get("question"), event.get("option"), "you")
    elif kind == "take_past":
        answers = event.get("answers")
        if not isinstance(answers, (list, tuple)) or not answers:
            raise Conflict("Past decisions answer none of the open questions")
        for pair in answers:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2 or not all(isinstance(x, str) for x in pair):
                raise BadRequest("The kept answers are damaged")
            set_answer(desk, pair[0], pair[1], "past")
    elif kind == "option":
        add_option(desk, event.get("question"), event.get("value"))
    elif kind == "add_rule":
        add_rule(desk, event.get("field"), event.get("value"), event.get("outcome"))
    elif kind == "remove_rule":
        remove_rule(desk, event.get("rule"))
    elif kind == "launch":
        launch(desk)
    elif kind == "request":
        receive(desk, event.get("row") if isinstance(event.get("row"), dict) else {})
    elif kind == "next_week":
        if not desk.sample:
            raise Conflict("The sample requests belong to the sample history. Send your own below.")
        known = {x["row"]["id"] for x in desk.live}
        waiting = [r for r in read_csv(SAMPLE_NEXT) if r["id"] not in known]
        if not waiting:
            raise Conflict("All sample requests are in")
        for row in waiting:
            receive(desk, row)
    elif kind == "decide":
        x = next((x for x in desk.live if x["row"]["id"] == event.get("id")), None)
        if not x or event.get("outcome") not in list(OUTCOMES):
            raise BadRequest("There is no such request or result")
        if x["who"]:
            raise Conflict(f'{x["row"]["id"]} is already decided')
        x |= {"who": "person", "outcome": event["outcome"]}
        x["row"]["decided"] = event["outcome"]
    else:
        raise BadRequest("Unknown step")
    return desk


def replay(events: list[dict]) -> Desk:
    desk = new_desk()
    for e in events:
        desk = apply(desk, e)
    return desk


# ---- what the page shows ----

def title(draft: Draft, question: str) -> str:
    if question == "rest":
        return "What happens to a request that no sentence covers?"
    if question.startswith("order:"):
        return "Two sentences cover the same request. Which one wins?"
    return f'What does "{draft.conditions[question]["word"]}" mean?'


def option_label(draft: Draft, question: str, key: str) -> str:
    if question == "rest":
        return OUTCOMES[key]
    if question.startswith("order:"):
        return next(r["quote"] for r in draft.rules if r["id"] == key)
    return next(o["label"] for o in draft.conditions[question]["options"] if o["key"] == key)


def quotes(draft: Draft, question: str) -> list[str]:
    if question == "rest":
        return []
    if question.startswith("order:"):
        return [option_label(draft, question, k) for k in question.split(":")[1:]]
    return [r["quote"] for r in draft.rules if question in r["when"]]


def same_question(one: Draft, two: Draft, question: str) -> bool:
    """A new ask gives its words the same ids again, so the id alone does not tell."""
    try:
        return title(one, question) == title(two, question) and quotes(one, question) == quotes(two, question)
    except (KeyError, StopIteration):
        return False


def idle(draft: Draft, busy: set[str]) -> list[str]:
    """Open questions whose answer changed no request so far."""
    implied = closure(draft.order)
    ids = [r["id"] for r in draft.rules]
    outcome = {r["id"]: r["outcome"] for r in draft.rules}
    out = [c for c, x in draft.conditions.items() if len(x["options"]) > 1 and c not in draft.answers]
    out += [f"order:{a}:{b}" for a in ids for b in ids
            if a < b and outcome[a] != outcome[b] and (a, b) not in implied and (b, a) not in implied]
    if not draft.rest:
        out.append("rest")
    return [q for q in out if q not in busy]


def message(draft: Draft, after: dict, taken: list, past: dict[str, dict], total: int) -> str:
    """The note to the people who asked, ready to send."""
    lines = []
    ask = after["questions"]
    if ask:
        lines.append(f"Before we switch this on, {len(ask)} {'answer' if len(ask) == 1 else 'answers'} from you, please:")
    for n, q in enumerate(ask, 1):
        labels = " / ".join(option_label(draft, q["id"], o["key"]) for o in q["options"])
        hit = [past[i] for i in q["rows"] if i in past]
        about = f" It changes {len(hit)} of {total} past requests" if hit else " A new request is waiting for it"
        about += f", for example {hit[0]['id']} ({hit[0]['customer']}, ${hit[0]['amount']:,})." if hit else "."
        lines.append(f"{n}. {title(draft, q['id'])} {labels}.{about}")
    if taken:
        lines.append(("\n" if lines else "") + "We take these from how you decided so far. Tell us if one is wrong:")
        for q, key in taken:
            what = title(draft, q) if not q.startswith("order:") else (
                f'Both apply: {" / ".join(quotes(draft, q))} Which wins?')
            lines.append(f"- {what} {option_label(draft, q, key)}")
    return "\n".join(lines) or "No open question changes a request. Nothing to ask."


@lru_cache(maxsize=32)
def analyse(draft_json: str, rows_json: str) -> str:
    """Pure and slow enough to keep. Every visitor starts from the same sample."""
    d = json.loads(draft_json)
    draft = Draft(d["rules"], d["conditions"], d["rest"], d["answers"], {tuple(p) for p in d["order"]})
    rows = json.loads(rows_json)
    now = assess(draft, rows)
    settled, after = settled_by_past(draft, rows)
    return json.dumps({"now": now | {"possible": [sorted(p) for p in now["possible"]]}, "settled": settled,
                       "after": after | {"possible": [sorted(p) for p in after["possible"]]},
                       "odd": unwritten(draft, rows)})


def as_json(draft: Draft) -> str:
    return json.dumps({"rules": draft.rules, "conditions": draft.conditions, "rest": draft.rest,
                       "answers": draft.answers, "order": sorted(draft.order)}, sort_keys=True)


def view(desk: Desk) -> dict:
    d, rows = desk.draft, pool(desk)
    found = json.loads(analyse(as_json(d), json.dumps(rows, sort_keys=True)))
    reading = Reading(d)
    past = {r["id"]: r for r in desk.past}
    quote = {r["id"]: r["quote"] for r in d.rules} | {"rest": "No sentence covers it"}
    table = [r | {"possible": p, "because": [quote[x] for x in reading.deciding(r)]}
             for r, p in zip(desk.past, found["now"]["possible"])]
    decided = [r for r in table if len(r["possible"]) == 1]
    compared = [r for r in decided if r["decided"]]

    def show(q: dict) -> dict:
        return {"id": q["id"], "title": title(d, q["id"]), "quotes": quotes(d, q["id"]),
                "past": [i for i in q["rows"] if i in past], "waiting": [i for i in q["rows"] if i not in past],
                "of": q["of"], "best": q["best"]["key"] if q["best"]["told"] else None,
                "takes_number": q["id"] in d.conditions and any(
                    len(o["tests"]) == 1 and o["tests"][0][0] in ("amount", "customer_months", "days_since_order",
                                                                  "days_since_delivery", "days_since_last_credit")
                    for o in d.conditions[q["id"]]["options"]),
                "options": [{"key": o["key"], "label": option_label(d, q["id"], o["key"]), "fits": o["fits"],
                             "left": sum(i in past for i in o["left_rows"])} for o in q["options"]]}

    busy = {q["id"] for q in found["now"]["questions"]}  # questions that still change a result
    answered = [{"id": q, "title": title(d, q), "label": option_label(d, q, k), "by": desk.source.get(q, "you"),
                 "quotes": quotes(d, q)} for q, k in answers_of(desk).items()]
    live = []
    for x in desk.live:
        ver = desk.versions[x["version"] - 1]["draft"]
        texts = {r["id"]: r["quote"] for r in ver.rules} | {"rest": "No sentence covers it"}
        # Settled by the draft: the whole request has one result now, or this question no longer matters to it.
        draft_says = judge(reading, x["row"])
        live.append({k: x[k] for k in ("version", "outcome", "who", "possible", "would_now")}
                    | {"row": x["row"], "because": [texts[b] for b in x["because"]],
                       "questions": [{"id": q, "title": title(ver, q), "quotes": quotes(ver, q),
                                      "settled": draft_says["who"] is not None or (
                                          same_question(ver, d, q) and q not in draft_says["questions"])} for q in x["questions"]]})
    return {
        "ask": desk.ask, "sentences": sentence_list(desk), "outcomes": OUTCOMES, "sample": desk.sample,
        "reading": {k: desk.spec[k] for k in ("by", "reader", "why")},
        "total": len(desk.past), "auto": len(decided), "hand": len(desk.past) - len(decided),
        "hand_amount": round(sum(r["amount"] for r in table if len(r["possible"]) > 1), 2),
        "agree": sum(r["possible"][0] == r["decided"] for r in compared), "compared": len(compared),
        "questions": [show(q) for q in found["now"]["questions"]],
        "answered": answered,
        "idle": [{"id": q, "title": title(d, q), "quotes": quotes(d, q)} for q in idle(d, busy)],
        "from_past": {"count": len(found["settled"]), "left_questions": len(found["after"]["questions"]),
                      "hand": sum(len(p) > 1 for p in found["after"]["possible"][:len(desk.past)])},
        "message": message(d, found["after"], found["settled"] + [
            [q, k] for q, k in answers_of(desk).items() if desk.source.get(q) == "past"], past, len(desk.past)),
        "odd": {"rows": [i for i in found["odd"]["rows"] if i in past], "rule": found["odd"]["rule"]},
        "versions": [{k: v[k] for k in ("n", "released", "differ", "held_past")} for v in desk.versions],
        "changed": not desk.versions or desk.versions[-1]["draft"] != d,
        "next_week": len({r["id"] for r in read_csv(SAMPLE_NEXT)} - {x["row"]["id"] for x in desk.live})
        if desk.sample else 0,
        "live": live, "rows": table, "csv": write_csv(desk.past),
    }


def answers_of(desk: Desk) -> dict[str, str]:
    d = desk.draft
    ids = {r["id"] for r in d.rules if not r.get("added")}
    out = dict(d.answers)
    out |= {"order:" + ":".join(sorted(p)): p[0] for p in sorted(d.order) if set(p) <= ids}
    if d.rest and not desk.spec["rest"]:
        out["rest"] = d.rest
    return out


def sentence_list(desk: Desk) -> list[dict]:
    """The ask in its own order, with the words that carry a condition marked."""
    d, out = desk.draft, []
    for r in d.rules:
        words = [{"id": c, "word": d.conditions[c]["word"],
                  "state": "exact" if len(d.conditions[c]["options"]) == 1 else
                  "answered" if c in d.answers else "open",
                  "label": option_label(d, c, d.answers.get(c, d.conditions[c]["options"][0]["key"]))}
                 for c in r["when"]]
        out.append({"quote": r["quote"], "rule": r["id"], "outcome": r["outcome"], "words": words,
                    "added": bool(r.get("added")), "note": ""})
    for n in desk.spec["notes"]:
        out.append({"quote": n["quote"], "rule": None, "outcome": n.get("rest"), "words": [], "added": False,
                    "note": n.get("note") or "Everything else"})
    flat = " ".join(desk.ask.split())
    out.sort(key=lambda s: (s["added"], flat.find(s["quote"])))
    return out
