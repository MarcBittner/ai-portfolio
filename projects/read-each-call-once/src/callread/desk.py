"""Who may move to the shared read, which change to it may go out, and what it costs."""
import json
from functools import cache
from pathlib import Path

from pydantic import BaseModel, Field

from . import model
from .reading import Fact, Line, Read, by_phrases, lines_of, verified
from .rules import BadRule, answer, parse

HERE = Path(__file__).parent / "data"
SHARED_PRICE_IN, SHARED_PRICE_OUT, OUT_TOKENS_PER_FACT = 2.5, 10, 30
CHARS_PER_TOKEN = 4


class Refused(ValueError):
    pass


class Draft(BaseModel):
    label: str = Field(default="Your version", max_length=80)
    facts: list[Fact] = Field(max_length=20)
    reads: dict[str, Read] = Field(default={}, max_length=60)


class Feature(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    rule: str = Field(max_length=2000)


class State(BaseModel):
    live: Draft | None = None
    draft: Draft | None = None
    on: list[str] = Field(default=[], max_length=20)
    features: list[Feature] = Field(default=[], max_length=6)
    calls_day: int = Field(default=18_000, ge=1, le=10_000_000)
    call_tokens: int = Field(default=1_900, ge=50, le=200_000)


class Call(BaseModel):
    id: int
    title: str
    lines: list[Line]
    truth: dict[str, bool]


@cache
def calls() -> list[Call]:
    out = []
    for block in (HERE / "calls.txt").read_text().split("# ")[1:]:
        head, body = block.split("\n", 1)
        number, title, truth = head.split(" | ")
        said = set(truth.split()) - {"-"}
        out.append(Call(id=int(number), title=title, lines=lines_of(body), truth={n: n in said for n in names()}))
    return out


@cache
def teams() -> list[dict]:
    return json.loads((HERE / "teams.json").read_text())


@cache
def _versions() -> dict:
    return json.loads((HERE / "versions.json").read_text())


@cache
def names() -> frozenset[str]:
    return frozenset(f["name"] for f in _versions()["facts"])


def version(n: str) -> Draft:
    changed = _versions()["changes"].get(n, {})
    return Draft(label=_versions()["names"][n], facts=[Fact(**{**f, **changed.get(f["name"], {})}) for f in _versions()["facts"]])


def check_facts(facts: list[Fact]):
    if sorted(f.name for f in facts) != sorted(names()):
        raise Refused(f"A version needs exactly these facts: {', '.join(sorted(names()))}.")


def read_all(draft: Draft) -> dict[int, Read]:
    check_facts(draft.facts)
    out = {}
    for c in calls():
        kept = draft.reads.get(str(c.id))
        out[c.id] = verified(kept, c.lines, draft.facts) if kept and kept.by == "model" else by_phrases(c.lines, draft.facts)
    return out


def values(read: Read) -> dict:
    return {k: f.value for k, f in read.facts.items()}


def consumers(state: State) -> list[dict]:
    extra = [{"id": f"feature-{i}", "name": f.name, "word": "", "asks": f.rule, "rule": f.rule, "yes": "Yes", "no": "No", "feature": True}
             for i, f in enumerate(state.features)]
    taken = [t["name"].lower() for t in [*teams(), *extra]]
    if len(taken) != len(set(taken)):
        raise BadRule("That name is taken. Give the feature another name.")
    for t in extra:
        parse(t["rule"], set(names()))
    return [*teams(), *extra]


def score(t: dict, reads: dict[int, Read]) -> dict:
    rule = parse(t["rule"], set(names()))
    got = {c.id: answer(rule, values(reads[c.id])) for c in calls()}
    want = {c.id: answer(rule, c.truth) for c in calls()}
    return {"answers": got, "right": sum(got[i] is want[i] for i in got), "wrong": [i for i in got if got[i] not in (want[i], None)],
            "unsure": [i for i in got if got[i] is None],
            "never": [c.id for c in calls() if t.get("never") and got[c.id] and c.truth[t["never"]]]}


def own(t: dict) -> dict:
    """What the team's own prompt answers today, kept as the list of calls it gets wrong."""
    rule = parse(t["rule"], set(names()))
    want = {c.id: answer(rule, c.truth) for c in calls()}
    return {"answers": {i: w != (i in t["own_wrong"]) for i, w in want.items()}, "right": len(want) - len(t["own_wrong"]), "wrong": sorted(t["own_wrong"])}


def bill_lines(state: State, facts: list[Fact]) -> list[dict]:
    """What each read costs a day: the shared one first, then every team's own."""
    prompt = round(len(model.prompt(facts)) / CHARS_PER_TOKEN)
    reads = [("shared", f"Shared read, {len(facts)} facts", prompt, SHARED_PRICE_IN, OUT_TOKENS_PER_FACT * len(facts), SHARED_PRICE_OUT)]
    reads += [(t["id"], t["name"], t["prompt_tokens"], t["price_in"], t["out_tokens"], t["price_out"]) for t in teams()]
    return [{"id": i, "name": name, "prompt": asked, "price_in": low, "out": out, "price_out": high,
             "day": ((state.call_tokens + asked) * low + out * high) * state.calls_day / 1e6} for i, name, asked, low, out, high in reads]


def money(state: State, facts: list[Fact], on: list[str]) -> float:
    """The bill for one day: one shared read of each call, if anybody uses it, and the own reads of the teams still outside."""
    return sum(x["day"] for x in bill_lines(state, facts) if (on if x["id"] == "shared" else x["id"] not in on))


def _calls(ids: list[int]) -> str:
    return ("call " if len(ids) == 1 else "calls ") + ", ".join(map(str, ids))


def judge(state: State, draft: Draft) -> dict:
    """One row a team. A team outside must do no worse than with its own prompt. A team already on it must lose no call."""
    reads = read_all(draft)
    before = read_all(state.live) if state.live else None
    rows, broken = [], []
    for t in consumers(state):
        now = score(t, reads)
        row = {"id": t["id"], "name": t["name"], "rule": t["rule"], "feature": bool(t.get("feature")), "shared": now}
        row["own"] = None if t.get("feature") else own(t)
        inside = bool(t.get("feature")) or t["id"] in state.on
        if inside and before:
            old = score(t, before)
            row["was"] = old["right"]
            fell = set(now["wrong"] + now["unsure"]) - set(old["wrong"] + old["unsure"])
            worse = sorted(set(now["never"]) - set(old["never"]))
            lost = sorted(fell | set(worse))
            row |= {"lost": lost, "verdict": "breaks" if lost else "keeps", "why": "No call gets worse"}
            if worse:
                row["why"] = f"It {t['never_text']}: {_calls(worse)}"
            elif lost:
                row["why"] = f"Right before, not right now: {_calls(lost)}"
            if lost:
                broken.append(t["name"])
        elif inside:
            row |= {"lost": [], "verdict": "keeps", "why": "New feature, nothing to compare with yet"}
        elif t.get("live"):
            row |= {"lost": [], "verdict": "outside", "why": "Needs its answer during the call. The shared read comes after it"}
        elif now["never"]:
            row |= {"lost": now["never"], "verdict": "blocked", "why": f"It {t['never_text']}: {_calls(now['never'])}"}
        elif now["right"] < row["own"]["right"]:
            row |= {"lost": now["wrong"], "verdict": "blocked", "why": "Its own prompt is right more often"}
        else:
            row |= {"lost": [], "verdict": "ready", "why": "No worse than its own prompt"}
        rows.append(row)
    joins = [r["id"] for r in rows if r["verdict"] == "ready"]
    after = sorted({*[i for i in state.on if i in {t["id"] for t in teams()}], *joins})
    return {"rows": rows, "broken": broken, "joins": joins, "after": after, "bill": money(state, draft.facts, after),
            "reads": reads, "by_model": sum(r.by == "model" for r in reads.values()), "label": draft.label, "facts": draft.facts}


def desk(state: State) -> dict:
    if state.on and not state.live:
        raise Refused("A team is marked as moved, but no version is in use. Press “Reset sample data”.")
    everyone = consumers(state)
    same = [t for t in teams() if t["word"]]
    apart = [c.id for c in calls() if len({own(t)["answers"][c.id] for t in same}) > 1]
    rules = [parse(t["rule"], set(names())) for t in same]
    meaning = [c.id for c in calls() if c.id in apart and len({answer(r, c.truth) for r in rules}) > 1]
    shown = judge(state, state.draft) if state.draft else None
    live = judge(state.model_copy(update={"draft": None}), state.live) if state.live else None
    return {
        "calls": [{"id": c.id, "title": c.title, "lines": c.lines, "truth": c.truth} for c in calls()],
        "teams": [{**{k: t.get(k) for k in ("id", "name", "word", "asks", "rule", "yes", "no", "feature", "live")},
                   "own": None if t.get("feature") else own(t)} for t in everyone],
        "apart": apart, "meaning": meaning,
        "draft": shown, "live": live, "bill": {"today": money(state, [], []), "live": money(state, state.live.facts, state.on) if state.live else None,
                 "lines": bill_lines(state, (state.draft or state.live or version("1")).facts)},
        "versions": {n: version(n) for n in _versions()["names"]}, "model": model.configured(),
    }


def release(state: State) -> State:
    if not state.draft:
        raise Refused("There is no version to release. Try one first.")
    got = judge(state, state.draft)
    if got["broken"]:
        raise Refused(f"Not released. It would break {' and '.join(got['broken'])}.")
    if not got["after"]:
        raise Refused("Not released. No team is ready for it, so it would only add a read.")
    return state.model_copy(update={"live": state.draft, "draft": None, "on": got["after"]})


def contract(state: State) -> dict:
    if not state.live:
        raise Refused("No version is in use yet. Release one first.")
    users = [t for t in consumers(state) if t.get("feature") or t["id"] in state.on]
    fact = {"type": "object", "required": ["yes"], "properties": {"yes": {"type": "boolean"}, "line": {"type": "integer"}, "quote": {"type": "string"}}}
    return {"version": state.live.label, "facts": [f.model_dump() for f in state.live.facts], "prompt": model.prompt(state.live.facts),
            "answer_schema": {"type": "object", "required": ["facts"], "properties": {"facts": {
                "type": "object", "required": sorted(names()), "properties": {n: fact for n in sorted(names())}}}},
            "used_by": [{"name": t["name"], "rule": t["rule"], "calls_that_must_stay_right": _kept(t, state.live)} for t in users]}


def _kept(t: dict, live: Draft) -> list[int]:
    got = score(t, read_all(live))
    return sorted(set(got["answers"]) - set(got["wrong"]) - set(got["unsure"]))


