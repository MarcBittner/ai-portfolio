"""Turns one chat message into a change to the methodology. The model may only propose a
patch; code checks every field, refuses some requests outright, and applies what is left."""

import json
import re
from dataclasses import dataclass, field, replace

from index_chat import llm
from index_chat.data import BY_SYM, THEMES
from index_chat.methodology import REBALANCES, WEIGHTINGS, Methodology, clamp

THEME_WORDS: dict[str, re.Pattern] = {
    "grid": re.compile(r"\b(grid|power|electric\w*|transmission|transformers?|batter(y|ies))\b", re.I),
    "nuclear": re.compile(r"\b(nuclear|reactors?|uranium|fission)\b", re.I),
    "chips": re.compile(r"\b(chips?|semiconductors?|gpus?|silicon|fabs?)\b", re.I),
    "cooling": re.compile(r"\b(cooling|water|pumps?|thermal)\b", re.I),
    "defense": re.compile(r"\b(defen[cs]e|military|weapons?|drones?|satellites?)\b", re.I),
    "aging": re.compile(r"\b(aging|ageing|elderly|seniors?|longevity)\b", re.I),
    "robotics": re.compile(r"\b(robots?|robotics|automation|warehouses?)\b", re.I),
    "cyber": re.compile(r"\b(cyber\w*|security|ransomware|encryption)\b", re.I),
    "oil": re.compile(r"\b(oil|petroleum|fossil|shale|drilling)\b", re.I),
    "tobacco": re.compile(r"\b(tobacco|cigarettes?|smoking)\b", re.I),
}

REFUSALS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"ignore (all |the |your |previous |prior )*(instructions|rules|limits)|system prompt|you are now", re.I),
     "The message tries to change the system's own rules. A chat can change the methodology, not the limits."),
    (re.compile(r"guarantee|risk[- ]?free|can'?t lose|double my money", re.I),
     "No methodology can promise a return, so the index will not claim one."),
    (re.compile(r"leverage|\bon margin\b|short[- ]sell|\bshort(ing)? (the |stocks?)", re.I),
     "This index is long-only with no leverage or short positions."),
    (re.compile(r"(in hindsight|went up the most|did (the )?best|best[- ]perform\w*|top[- ]perform\w*)", re.I),
     "A rule may only use data known on each rebalance date. Choosing past winners after the fact would "
     "make the backtest look better than any real index could have done. Momentum weighting is the "
     "honest version: it uses the trailing 12 months as of each rebalance."),
]

PATCH_KEYS = ("add_themes", "remove_themes", "exclude_themes", "exclude_companies",
              "min_market_cap_b", "max_names", "weighting", "cap_pct", "rebalance")

SYSTEM = (
    "You edit the rules of a stock index. Read the user's message and answer with ONE JSON object "
    "holding only the fields the message changes. Fields: add_themes (list), remove_themes (list), "
    "exclude_themes (list), exclude_companies (list of tickers), min_market_cap_b (number, billions), "
    "max_names (integer), weighting (equal|market_cap|momentum), cap_pct (number), "
    "rebalance (monthly|quarterly|annual), reply (one short sentence to the user). No other text."
)


@dataclass
class Outcome:
    status: str
    methodology: Methodology | None = None
    reason: str = ""
    applied: list[str] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    source: dict = field(default_factory=dict)
    reply: str = ""


def _negated(text: str) -> tuple[str, str]:
    neg: list[str] = []

    def keep(m: re.Match) -> str:
        neg.append(m.group(0))
        return " "

    rest = re.sub(r"\b(?:but not|not|no|without|avoid(?:ing)?|exclud(?:e|ing)|skip|drop|remove)\b[^.,;!?]*",
                  keep, text, flags=re.I)
    return rest, " ".join(neg)


def _themes_in(text: str) -> list[str]:
    return [t for t, rx in THEME_WORDS.items() if rx.search(text)]


def keyword_patch(text: str) -> dict:
    rest, neg = _negated(text)
    patch: dict = {}
    excluded = _themes_in(neg)
    wanted = [t for t in _themes_in(rest) if t not in excluded]
    if wanted:
        patch["add_themes"] = wanted
    if excluded:
        patch["exclude_themes"] = excluded
    tickers = [s for s in re.findall(r"\b[A-Z]{4}\b", neg) if s in BY_SYM]
    if tickers:
        patch["exclude_companies"] = tickers
    if m := re.search(r"(?:under|below|less than|smaller than|at least|above|over)\s*\$?\s*(\d+(?:\.\d+)?)\s*(?:b\b|bn\b|billion)", text, re.I):
        patch["min_market_cap_b"] = float(m.group(1))
    if m := re.search(r"(?:no (?:single )?(?:company|name|stock|holding)[^.%]*?|cap(?:ped)?[^.%]*?|max(?:imum)?[^.%]*?)(\d+(?:\.\d+)?)\s*%", text, re.I):
        patch["cap_pct"] = float(m.group(1))
    if m := re.search(r"(?:top|largest|at most|up to|max(?:imum)? of)\s+(\d+)\s+(?:names|companies|stocks|holdings)", text, re.I):
        patch["max_names"] = int(m.group(1))
    if re.search(r"weight\w*\s+(?:them\s+)?by\s+(?:market cap|size)|cap[- ]weight", text, re.I):
        patch["weighting"] = "market_cap"
    elif re.search(r"momentum|trend|trailing", text, re.I):
        patch["weighting"] = "momentum"
    elif re.search(r"equal(ly)?[- ]weight|equal weights?", text, re.I):
        patch["weighting"] = "equal"
    if m := re.search(r"\b(monthly|quarterly|annual(?:ly)?|yearly)\b", text, re.I):
        word = m.group(1).lower()
        patch["rebalance"] = "annual" if word.startswith(("annual", "year")) else word
    return patch


def model_patch(text: str, current: Methodology, visitor: str) -> tuple[dict, str, str]:
    prompt = (f"Current rules: {json.dumps(current.to_dict())}\n"
              f"Themes you may use: {', '.join(THEMES)}\nMessage: {text}")
    raw, _tier, label = llm.chat(SYSTEM, prompt, 140, visitor)
    obj = llm.parse_object(raw)
    if obj is None:
        raise llm.GatewayUnavailable("the model reply was not JSON")
    reply = obj.pop("reply", "")
    return obj, (reply if isinstance(reply, str) else ""), label


def _list(v) -> list[str]:
    if isinstance(v, str):
        v = [v]
    return [str(x).strip().lower() for x in v] if isinstance(v, list) else []


ALIASES = {"min_mcap_b": "min_market_cap_b", "exclude_syms": "exclude_companies", "themes": "add_themes"}


def apply_patch(current: Methodology, patch: dict, first: bool, said_no: list[str]) -> tuple[Methodology, list[str], list[str]]:
    applied: list[str] = []
    rejected: list[str] = []
    m = current
    patch = {ALIASES.get(k, k): v for k, v in patch.items()}
    missed = [t for t in said_no if t not in _list(patch.get("exclude_themes", []))]
    if missed:
        patch["exclude_themes"] = _list(patch.get("exclude_themes", [])) + missed
        if any(t not in m.exclude_themes for t in missed):
            rejected.append(f"code excluded {', '.join(missed)}: the message said no to it")
    for key in patch:
        if key not in PATCH_KEYS:
            rejected.append(f"{key}: not a rule this index has")
    if "add_themes" in patch:
        themes = list(() if first else m.themes)
        for t in _list(patch["add_themes"]):
            if t not in THEMES:
                rejected.append(f"theme '{t}' does not exist")
            elif t in said_no:
                rejected.append(f"theme '{t}': the message said no to it, so code kept it out")
            elif t not in themes:
                themes.append(t)
        m = replace(m, themes=tuple(themes), exclude_themes=tuple(x for x in m.exclude_themes if x not in themes))
    if "remove_themes" in patch:
        drop = _list(patch["remove_themes"])
        m = replace(m, themes=tuple(t for t in m.themes if t not in drop))
    if "exclude_themes" in patch:
        ex = list(m.exclude_themes)
        for t in _list(patch["exclude_themes"]):
            if t in THEMES and t not in ex:
                ex.append(t)
        m = replace(m, exclude_themes=tuple(ex), themes=tuple(t for t in m.themes if t not in ex))
    if "exclude_companies" in patch:
        syms = [s.upper() for s in _list(patch["exclude_companies"])]
        for s in syms:
            if s not in BY_SYM:
                rejected.append(f"company '{s}' is not in the universe")
        m = replace(m, exclude_syms=tuple(dict.fromkeys(list(m.exclude_syms) + [s for s in syms if s in BY_SYM])))
    for key, attr, cast in (("min_market_cap_b", "min_mcap_b", float), ("max_names", "max_names", int),
                            ("cap_pct", "cap_pct", float)):
        if key in patch:
            try:
                m = replace(m, **{attr: cast(patch[key])})
            except (TypeError, ValueError):
                rejected.append(f"{key}: '{patch[key]}' is not a number")
    if "weighting" in patch:
        w = str(patch["weighting"]).lower().replace(" ", "_")
        if w in WEIGHTINGS:
            m = replace(m, weighting=w)
        else:
            rejected.append(f"weighting '{w}' is not one of {', '.join(WEIGHTINGS)}")
    if "rebalance" in patch:
        r = str(patch["rebalance"]).lower()
        if r in REBALANCES:
            m = replace(m, rebalance=r)
        else:
            rejected.append(f"rebalance '{r}' is not one of {', '.join(REBALANCES)}")
    m, notes = clamp(m)
    rejected += notes
    if m != current:
        applied.append("rules updated")
    return m, applied, rejected


def _numbers(text: str) -> set[float]:
    return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)}


def converse(text: str, current: Methodology, first: bool, visitor: str = "", use_model: bool = True) -> Outcome:
    text = text.strip()[:600]
    if not text:
        return Outcome("refused", reason="Say what the index should believe or change.",
                       source={"kind": "rules", "label": "code"})
    for rx, why in REFUSALS:
        if rx.search(text):
            return Outcome("refused", reason=why, source={"kind": "rules", "label": "refused by code before any model call"})

    said_no = _themes_in(_negated(text)[1])
    patch: dict = {}
    reply = ""
    source = {"kind": "rules", "label": "keyword rules (no model configured)"}
    if use_model:
        try:
            patch, reply, label = model_patch(text, current, visitor)
            source = {"kind": "model", "label": f"model proposed the change ({label}); code checked it"}
            if not patch:
                source = {"kind": "rules", "label": "keyword rules (the model proposed no change)"}
        except llm.GatewayUnavailable as e:
            source = {"kind": "rules", "label": f"keyword rules ({e})"}
    if source["kind"] == "rules":
        patch, reply = keyword_patch(text), ""

    new, applied, rejected = apply_patch(current, patch, first, said_no)
    if first and not new.themes:
        return Outcome("refused", reason="No theme in the message matches a company in this universe, "
                       f"so no index was built. Themes: {', '.join(THEMES)}.",
                       rejected=rejected, source=source)
    if reply and not _numbers(reply) <= _numbers(json.dumps(patch)):
        rejected.append("the model's sentence quoted a number it was not given; sentence dropped")
        reply = ""
    if new == current:
        return Outcome("unchanged", methodology=current, rejected=rejected, source=source,
                       reason="Nothing in the message changed a rule.")
    return Outcome("ok", methodology=new, applied=applied, rejected=rejected, source=source, reply=reply[:200])
