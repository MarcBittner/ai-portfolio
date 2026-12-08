"""Plain-English layout description -> Params. A rule parser (always available) and a model parser whose output is checked against the text."""

import json
import re

from . import llm
from .generate import Params, validate
from .model import SIZES

_NUM = r"(\d+(?:\.\d+)?)"
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
FIELDS = ["hazard", "branches", "heads_per_branch", "head_spacing", "line_spacing", "branch_size", "main_size", "static", "residual", "test_flow"]


def _norm(text: str) -> str:
    t = text.lower().replace("-", " ")
    for w, n in WORDS.items():
        t = re.sub(rf"\b{w}\b", str(n), t)
    t = t.replace("½", ".5").replace("1 1/4", "1.25").replace("1 1/2", "1.5").replace("2 1/2", "2.5")
    return t


def _size(s: str) -> str | None:
    return s if s in SIZES else None


def rules(text: str) -> dict:
    t = _norm(text)
    out: dict = {}
    if m := re.search(r"ordinary(?: hazard)?(?: group)? ?(1|2|i{1,2})\b", t):
        out["hazard"] = "ordinary2" if m.group(1) in ("2", "ii") else "ordinary1"
    elif "ordinary" in t:
        out["hazard"] = "ordinary1"
    elif "light" in t:
        out["hazard"] = "light"
    if m := re.search(rf"{_NUM} (?:branch|branches|branch lines?|lines|rows)\b", t):
        out["branches"] = int(float(m.group(1)))
    if m := re.search(rf"{_NUM} (?:heads?|sprinklers?)(?: (?:per|on each|on every|each))", t):
        out["heads_per_branch"] = int(float(m.group(1)))
    if m := re.search(rf"(?:heads?|sprinklers?) {_NUM} ?(?:ft|feet|foot|')? (?:apart|spacing|on centre|on center)", t) or re.search(
        rf"{_NUM} ?(?:ft|feet|foot|') (?:head )?spacing", t
    ):
        out["head_spacing"] = float(m.group(1))
    if m := re.search(rf"(?:lines?|branches|rows) {_NUM} ?(?:ft|feet|foot|')? apart", t) or re.search(rf"{_NUM} ?(?:ft|feet|foot|') (?:line|branch|row) spacing", t):
        out["line_spacing"] = float(m.group(1))
    for key, noun in (("branch_size", "branch|branches|branch lines?"), ("main_size", "main|feed main|cross main|riser")):
        m = re.search(rf"{_NUM} ?(?:in|inch|inches|\")(?: steel)? (?:{noun})", t)
        if m and (s := _size(m.group(1))):
            out[key] = s
    if m := re.search(rf"{_NUM} ?psi static", t) or re.search(rf"static {_NUM}", t):
        out["static"] = float(m.group(1))
    if m := re.search(rf"{_NUM} ?psi residual", t) or re.search(rf"residual {_NUM}", t):
        out["residual"] = float(m.group(1))
    if m := re.search(rf"{_NUM} ?gpm", t):
        out["test_flow"] = float(m.group(1))
    return out


SYSTEM = (
    "Extract a sprinkler layout as JSON with only these keys: hazard (light|ordinary1|ordinary2), branches, heads_per_branch, head_spacing, "
    "line_spacing, branch_size, main_size (inches as a string), static, residual, test_flow. Omit a key the text does not state. Reply with JSON only."
)


def _numbers(text: str) -> set[float]:
    return {float(x) for x in re.findall(r"\d+(?:\.\d+)?", _norm(text))}


def model_parse(text: str, visitor: str = "") -> tuple[dict, llm.Reply]:
    reply = llm.chat(SYSTEM, text, max_tokens=120, visitor=visitor)
    m = re.search(r"\{.*\}", reply.text, re.S)
    if not m:
        raise llm.Unavailable("the model did not return JSON")
    try:
        raw = json.loads(m.group(0))
    except ValueError:
        raise llm.Unavailable("the model returned invalid JSON") from None
    seen = _numbers(text)
    out: dict = {}
    for k, v in raw.items():
        if k not in FIELDS:
            continue
        if k == "hazard":
            if v in ("light", "ordinary1", "ordinary2"):
                out[k] = v
            continue
        try:
            num = float(v)
        except (TypeError, ValueError):
            continue
        if num in seen or any(w in text.lower() for w in WORDS if WORDS[w] == num):
            out[k] = str(v) if k.endswith("_size") else (int(num) if k in ("branches", "heads_per_branch") else num)
    return out, reply


def to_params(text: str, use_model: bool = False, visitor: str = "") -> dict:
    rule = rules(text)
    params, source, notes = dict(rule), "rule parser", []
    if use_model:
        try:
            got, reply = model_parse(text, visitor)
            extra = {k: v for k, v in got.items() if k not in rule}
            for k, v in got.items():
                if k in rule and rule[k] != v:
                    notes.append(f"model said {k}={v}, the text-matching rule says {rule[k]}; the rule value is kept")
            params.update(extra)
            source = f"model ({reply.source}), values checked against the text, rules win on conflict"
            notes.append(f"model contributed: {', '.join(extra) if extra else 'nothing new'}")
        except llm.Unavailable as e:
            notes.append(f"model not used: {e}; rule parser result shown")
    missing = [f for f in FIELDS if f not in params]
    if missing:
        notes.append("defaults used for: " + ", ".join(missing))
    p = Params(**params)
    validate(p)
    return {"params": p.model_dump(), "stated": sorted(params), "source": source, "notes": notes}
