"""Reads a design file, refuses what it cannot read in plain words, and edits it without losing the rest."""
import math
import re
from dataclasses import dataclass

import yaml

from . import catalogue as cat

KINDS = ("read", "model", "act", "reply", "memory")
MAX_TEXT, MAX_STEPS = 30000, 24
DEFAULT_LIMITS = {"p95_ms": 6000, "monthly_usd": 10000, "reviewer_hours_per_day": 8}
WRITERS = ("platform", "buyer", "publisher", "outside")


class DesignError(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass
class Step:
    id: str
    kind: str
    what: str
    title: str
    sources: tuple
    raw: dict
    known: bool = True
    holds: dict = None
    text_by: str = "platform"
    codes: tuple = ()
    external: bool = False
    must_have: bool = False
    ms: int = 0
    act: cat.Act = None
    fallback: str = ""
    tokens: tuple = (4000, 500)
    calls: int = 1
    share: float = 1.0


@dataclass
class Design:
    name: str
    goal: str
    asks: str
    data_region: str
    runs_per_day: float
    value_per_month: float
    limits: dict
    steps: dict
    placed: frozenset = frozenset()
    weak: list = None
    ignored: list = None
    unknown: list = None
    assumed: list = None

    @property
    def own(self) -> str | None:
        return self.asks if self.asks in cat.RIVAL else None

    @property
    def rival(self) -> str | None:
        return cat.RIVAL.get(self.asks)


def _load(text: str) -> dict:
    if len(text) > MAX_TEXT:
        raise DesignError([f"The file is too long: {len(text)} characters, at most {MAX_TEXT}."])
    if not text.strip():
        raise DesignError(["The design is empty."])
    try:
        if any(getattr(e, "anchor", None) for e in yaml.parse(text, Loader=yaml.SafeLoader)):
            raise DesignError(["YAML anchors and aliases are not read. Write the step out in full."])
        doc = yaml.safe_load(text)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        where = f" near line {mark.line + 1}" if mark else ""
        raise DesignError([f"This is not valid YAML{where}. Check the brackets, colons and indentation there."]) from None
    except (RecursionError, ValueError) as e:
        if isinstance(e, DesignError):
            raise
        raise DesignError(["This YAML cannot be read."]) from None
    if not isinstance(doc, dict) or not isinstance(doc.get("steps"), list) or not doc["steps"]:
        raise DesignError(["The design needs a list called steps with at least one step."])
    if len(doc["steps"]) > MAX_STEPS:
        raise DesignError([f"At most {MAX_STEPS} steps are read, this design has {len(doc['steps'])}."])
    return doc


def parse(text: str) -> Design:
    doc = _load(text)
    bad, assumed = [], []

    def number(source, key, default, low, high, where=""):
        value = source.get(key, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
                or not low <= value <= high:
            bad.append(f"{where}{key} must be a number from {low:,.0f} to {high:,.0f}.")
            return default
        return value

    def words(value, limit=200):
        return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]

    asks = str(doc.get("asks", "")).strip()
    if asks not in ("buyer", "publisher", "staff"):
        if asks:
            bad.append("asks must be buyer, publisher or staff.")
        asks = "buyer"
        assumed.append("asks is not stated. Assumed: buyer.")
    region = str(doc.get("data_region", "")).strip()
    if region not in ("us", "eu"):
        if region:
            bad.append("data_region must be us or eu.")
        region = "us"
        assumed.append("data_region is not stated. Assumed: us.")
    if "runs_per_day" not in doc:
        assumed.append("runs_per_day is not stated. Assumed: 1,000.")
    runs = number(doc, "runs_per_day", 1000, 1, 1e8)
    worth = number(doc, "value_per_month", 0, 0, 1e10)
    limits = dict(DEFAULT_LIMITS)
    given = doc.get("limits") or {}
    if not isinstance(given, dict):
        bad.append("limits must be a list of names and numbers.")
        given = {}
    for key, usual in DEFAULT_LIMITS.items():
        if key not in given:
            assumed.append(f"The limit {key} is not stated. Assumed: {usual:,}.")
        limits[key] = number(given, key, usual, 0, 1e9, "In limits, ")

    steps: dict[str, Step] = {}
    unknown = []
    for i, raw in enumerate(doc["steps"], 1):
        if not isinstance(raw, dict):
            bad.append(f"Step {i} is not a set of names and values.")
            continue
        sid = str(raw.get("id", ""))
        if not re.fullmatch(r"[A-Za-z][\w-]{0,30}", sid):
            bad.append(f"Step {i} needs an id of letters, digits, _ or -.")
            continue
        if sid in steps:
            bad.append(f"The id {sid} is used twice.")
            continue
        kinds = [k for k in KINDS if k in raw]
        if len(kinds) != 1:
            bad.append(f"Step {sid} needs exactly one of {', '.join(KINDS)}.")
            continue
        kind, what = kinds[0], raw[kinds[0]]
        if not isinstance(what, str) or not what.strip():
            bad.append(f"Step {sid}: {kind} must be a name.")
            continue
        sources = raw.get("from") or []
        if isinstance(sources, str):
            sources = [sources]
        if not isinstance(sources, list) or not all(isinstance(s, str) for s in sources):
            bad.append(f"Step {sid}: from must be a list of step ids.")
            sources = []
        step = Step(sid, kind, what, words(raw.get("title"), 60) or sid, tuple(dict.fromkeys(sources)), raw, holds={})
        if kind == "read":
            _read(step, raw, bad, unknown)
        elif kind == "act":
            step.act = cat.ACTS.get(what, cat.UNKNOWN_ACT)
            step.known = what in cat.ACTS
            step.title = words(raw.get("title"), 60) or (step.act.title if step.known else what[:60])
            step.ms = 200
            step.share = number(raw, "share", 1.0, 0, 1, f"Step {sid}: ")
            if not step.known:
                unknown.append(f"{sid}: the action {what[:60]} is not in the catalogue. Treated as one that commits money, "
                               "cannot be undone and is seen by outsiders.")
        elif kind == "model":
            _model(step, raw, bad, number)
        elif kind == "memory":
            step.ms, step.title = 40, words(raw.get("title"), 60) or "Agent memory"
            if what not in ("shared", "caller"):
                bad.append(f"Step {sid}: memory must be shared or caller.")
        elif what != "caller":
            bad.append(f"Step {sid}: reply must be caller. Use an act for a message to someone else.")
        steps[sid] = step
    for s in steps.values():
        for src in s.sources:
            if src not in steps:
                bad.append(f"Step {s.id} reads from {src[:40]}, which is not a step.")
            elif steps[src].kind in ("act", "reply"):
                bad.append(f"Step {s.id} reads from {src}, which gives nothing back.")
        if s.kind in ("model", "act", "reply", "memory") and not s.sources:
            bad.append(f"Step {s.id} needs from: the steps it gets its input from.")
    if not bad and (loop := _loop(steps)):
        bad.append(f"There is a loop through {', '.join(loop)}. Only memory may close a loop. "
                   "For repeated model calls set calls on the step.")
    if bad:
        raise DesignError(bad[:12])
    d = Design(words(doc.get("name"), 80) or "Unnamed design", words(doc.get("goal")), asks, region, runs, worth, limits,
               steps, unknown=unknown, assumed=assumed)
    _controls(d, doc.get("controls") or [])
    return d


def _read(step: Step, raw: dict, bad: list, unknown: list) -> None:
    src = cat.READS.get(step.what)
    described = "holds" in raw or "text_by" in raw
    base = src or (cat.Read(step.what[:60], "", {}, "outside", 300) if described else cat.UNKNOWN_READ)
    step.known = bool(src) or described
    step.title = str(raw.get("title") or (base.title if step.known else step.what))[:60]
    step.holds, step.text_by, step.codes = dict(base.holds), base.text_by, base.codes
    step.external, step.ms = base.external, base.ms
    step.must_have = raw.get("must_have") is True
    if not step.known:
        unknown.append(f"{step.id}: the source {step.what[:60]} is not in the catalogue. Treated as holding everyone's data "
                       "and text from outside. Add holds and text_by to say what it is.")
    if "holds" in raw:
        labels = raw["holds"] if isinstance(raw["holds"], list) else [raw["holds"]]
        wrong = [str(x)[:30] for x in labels if x not in cat.LABELS]
        if wrong:
            bad.append(f"Step {step.id}: holds does not know {', '.join(wrong)}. Use {', '.join(cat.LABELS)}.")
        step.holds = {x: base.holds.get(x, "private figure") for x in cat.LABELS if x in labels}
    if "text_by" in raw:
        if raw["text_by"] not in WRITERS:
            bad.append(f"Step {step.id}: text_by must be {', '.join(WRITERS)}.")
        else:
            step.text_by = raw["text_by"]
    if "codes" in raw:
        if not isinstance(raw["codes"], list) or not raw["codes"] or \
                not all(isinstance(c, str) and re.fullmatch(r"[A-Z][A-Z_]{0,39}", c) for c in raw["codes"]):
            bad.append(f"Step {step.id}: codes must be a list of names in capitals, such as BELOW_FLOOR.")
        else:
            step.codes = tuple(raw["codes"][:20])


def _model(step: Step, raw: dict, bad: list, number) -> None:
    for name in (step.what, raw.get("fallback")):
        if name is not None and not valid_model(name):
            bad.append(f"Step {step.id}: there is no model {str(name)[:30]}. Use large or small, then -global, -us or -eu.")
    step.fallback = raw.get("fallback") or ""
    tokens = raw.get("tokens", [4000, 500])
    if not isinstance(tokens, list) or len(tokens) != 2 or \
            not all(isinstance(t, int) and not isinstance(t, bool) and 0 <= t <= 2_000_000 for t in tokens):
        bad.append(f"Step {step.id}: tokens must be two whole numbers, in and out.")
    else:
        step.tokens = tuple(tokens)
    step.calls = number(raw, "calls", 1, 1, 50, f"Step {step.id}: ")


def valid_model(name) -> bool:
    size, _, region = str(name).partition("-")
    return size in cat.MODEL_SIZES and region in cat.MODEL_REGIONS


def order(steps: dict) -> list[str]:
    """Steps in running order. Memory is read as it was before the run, so it depends on nothing."""
    done, out = set(), []
    while len(out) < len(steps):
        ready = [s.id for s in steps.values() if s.id not in done and (s.kind == "memory" or set(s.sources) <= done)]
        if not ready:
            break
        out += ready
        done |= set(ready)
    return out


def _loop(steps: dict) -> list[str]:
    return [sid for sid in steps if sid not in set(order(steps))]


def _controls(d: Design, given) -> None:
    from . import flow
    d.weak, d.ignored, placed = [], [], set()
    if not isinstance(given, list):
        raise DesignError(["controls must be a list of entries with at and use."])
    offers = set(flow.offers(d))
    for c in given[:60]:
        if not isinstance(c, dict) or not isinstance(c.get("at"), str) or not isinstance(c.get("use"), str):
            raise DesignError(["Each control needs at (a step id) and use (a control name)."])
        at, use = c["at"], c["use"]
        if at not in d.steps:
            raise DesignError([f"The control {use[:40]} is placed at {at[:40]}, which is not a step."])
        if use in cat.WEAK_CONTROLS:
            title, why = cat.WEAK_CONTROLS[use]
            d.weak.append({"at": at, "use": use, "title": title, "why": why})
        elif use not in cat.CONTROLS:
            raise DesignError([f"There is no control {use[:40]}. Use {', '.join(cat.CONTROLS)}."])
        elif (at, use) in offers:
            placed.add((at, use))
        else:
            d.ignored.append({"at": at, "use": use, "title": cat.CONTROLS[use].title, "why": flow.why_not(d, at, use)})
    d.placed = frozenset(placed)


def _without_block(text: str, key: str) -> str:
    out, skipping = [], False
    for line in text.splitlines():
        if re.match(rf"{key}\s*:", line):
            skipping = True
            continue
        if skipping and line.strip() and not line[0].isspace() and not line.startswith("-"):
            skipping = False
        if not skipping:
            out.append(line)
    return "\n".join(out).rstrip("\n") + "\n"


def edit(text: str, controls: list | None = None, limits: dict | None = None,
         value: float | None = None) -> str:
    """Rewrites only the blocks that change. Comments and order elsewhere stay."""
    d = parse(text)
    doc = yaml.safe_load(text)
    if value is not None:
        doc["value_per_month"] = value
        text = _without_block(text, "value_per_month") + f"value_per_month: {value:.12g}\n"
    if limits is not None:
        doc["limits"] = merged = {**d.limits, **{k: v for k, v in limits.items() if k in d.limits}}
        text = _without_block(text, "limits")
        text += "limits: {" + ", ".join(f"{k}: {v:.12g}" for k, v in merged.items()) + "}\n"
    if controls is not None:
        doc["controls"] = [{"at": at, "use": use} for at, use in controls]
        text = _without_block(text, "controls")
        text += "controls:" + ("".join(f"\n  - {{at: {at}, use: {use}}}" for at, use in controls) or " []") + "\n"
    try:
        same = yaml.safe_load(text) == doc
    except yaml.YAMLError:
        same = False
    text = text if same else yaml.safe_dump(doc, sort_keys=False)
    parse(text)
    return text
