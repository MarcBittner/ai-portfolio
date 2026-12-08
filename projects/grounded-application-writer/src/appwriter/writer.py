"""Draft writers. Offline: copies matched facts into sentences. LLM: asks the gateway, then the checker filters."""
import math
from dataclasses import dataclass, field

from appwriter import gateway
from appwriter.checker import Verdict, check_text
from appwriter.facts import FACTS
from appwriter.mapper import Match, score
from appwriter.textutil import tokens

SYSTEM = (
    "You write short job-application sentences. Use ONLY the numbered facts given. "
    "Write one sentence per line. End every sentence with the id of the fact it uses, like [F3]. "
    "Do not add numbers, employers, titles or claims that are not in the fact."
)


@dataclass
class Draft:
    engine: str
    tier: str = "offline"
    label: str = ""
    fell_back: bool = False
    note: str = ""
    kept: list[dict] = field(default_factory=list)
    dropped: list[dict] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    cost: int = 0


def _fact_sentence(fid: str, text: str) -> str:
    t = text.rstrip(".")
    return f"{t}. [{fid}]"


def offline_lines(matches: list[Match]) -> list[str]:
    seen, out = set(), []
    for m in matches:
        if m.fact and m.fact.id not in seen:
            seen.add(m.fact.id)
            out.append(_fact_sentence(m.fact.id, m.fact.text))
    return out


def cost_credits(prompt: str, out: str) -> int:
    return max(1, math.ceil((len(prompt) + len(out)) / 400))


def build_prompt(matches: list[Match]) -> str:
    facts = {m.fact.id: m.fact.text for m in matches if m.fact}
    lines = [f"[{i}] {t}" for i, t in list(facts.items())[:2]]
    return "Facts:\n" + "\n".join(lines) + "\n\nWrite one sentence for each fact."


def generate(matches: list[Match], posting: str, engine: str, visitor: str = "", credits_left: int = 999) -> Draft:
    d = Draft(engine=engine)
    d.gaps = [m.requirement for m in matches if not m.fact]
    lines = offline_lines(matches)
    if engine == "llm":
        prompt = build_prompt(matches)
        if not gateway.configured():
            d.fell_back, d.note = True, "no model gateway configured; used the offline writer"
        elif credits_left < cost_credits(prompt, "x" * 300):
            d.fell_back, d.note = True, "not enough credits for a model call; used the offline writer"
        else:
            try:
                text, tier, label = gateway.chat(SYSTEM, prompt, visitor, max_tokens=60)
                d.tier, d.label = tier, label
                d.cost = cost_credits(prompt, text)
                verdicts = check_text(text, posting)
                d.dropped = _view([v for v in verdicts if not v.ok])
                good = [v.sentence for v in verdicts if v.ok]
                if good:
                    lines = good
                else:
                    d.fell_back, d.note = True, "no model sentence passed the checker; used the offline writer"
            except gateway.GatewayError as e:
                d.fell_back, d.note = True, f"model unavailable ({e}); used the offline writer"
    d.kept = _view(check_text("\n".join(lines), posting))
    return d


def _view(vs: list[Verdict]) -> list[dict]:
    return [{"sentence": v.sentence, "cited": v.cited, "flags": v.flags, "ok": v.ok} for v in vs]


def answer_lines(question: str, k: int = 2, floor: float = 0.15) -> list[Match]:
    rt = tokens(question)
    ranked = sorted(((score(rt, f.id), f) for f in FACTS), key=lambda x: -x[0])
    return [Match(question, f, round(s, 3), []) for s, f in ranked[:k] if s >= floor]
