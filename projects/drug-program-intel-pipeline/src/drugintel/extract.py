"""Entity extraction as a LangGraph: model reads, code verifies against the source text, one retry, then rules."""
import json
import os
import re
import urllib.request
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import vocab

SYSTEM = (
    "Read one pharma source record and reply with JSON only, using these keys: "
    '"drug", "other_names" (list), "company", "target", "indication", "phase", "acquired_company". '
    "Copy words from the record. Use an empty string when the record does not say. "
    "For a company purchase, set company to the buyer and acquired_company to the company bought."
)
CODE = r"\b[A-Z]{2,4}-\d{1,3}\b"
# Invented generic names follow the usual drug-name endings.
GENERIC = r"\b[a-z]{3,}(?:tide|rasib|kimab|tinib)\b"
COMPANY = r"\b(?:[A-Z][a-z]+ )+(?:Bio|Pharma|Therapeutics|Sciences|Oncology|Biologics)\b"
ENDINGS = {"IL-23", "GLP-1"}


def drug_names(text: str) -> list[str]:
    found = [(m.start(), m.group()) for m in re.finditer(CODE, text) if m.group() not in ENDINGS]
    found += [(m.start(), m.group().lower()) for m in re.finditer(GENERIC, text, re.I)]
    return list(dict.fromkeys(name for _, name in sorted(found)))


def read_rules(text: str) -> dict:
    companies = list(dict.fromkeys(re.findall(COMPANY, text)))
    if re.search(r"\b(acquisition of|acquired|to acquire)\b", text) and len(companies) >= 2:
        return {"company": companies[0], "acquired_company": companies[1]}
    names = drug_names(text)
    generic = [n for n in names if re.fullmatch(GENERIC, n)]
    drug = (generic or names or [""])[0]
    ranks = vocab.phases(text)
    return {
        "drug": drug,
        "other_names": [n for n in names if n != drug],
        "company": (companies or [""])[0],
        "target": (vocab.find(vocab.TARGETS, text) or [""])[0],
        "indication": (vocab.find(vocab.INDICATIONS, text) or [""])[0],
        "phase": vocab.PHASES[max(ranks)] if ranks else "",
        "acquired_company": "",
    }


def verify(raw: dict, text: str) -> tuple[dict | None, str]:
    """Return the normalised record, or the reason it cannot be trusted."""
    get = {k: str(raw.get(k) or "").strip() for k in ("drug", "company", "target", "indication", "phase",
                                                       "acquired_company")}
    others = [str(n).strip() for n in (raw.get("other_names") or []) if str(n).strip()]
    if both := re.fullmatch(r"(.+?)\s*\((?:formerly\s+)?(.+?)\)", get["drug"]):
        get["drug"], others = both[1], [*others, both[2]]
    low = text.lower()
    for value in [get["drug"], get["company"], get["acquired_company"], *others]:
        if value and value.lower() not in low:
            return None, f"'{value}' is not in the record"
    if get["acquired_company"]:
        if not get["company"] or get["company"] == get["acquired_company"]:
            return None, "a purchase needs a buyer and a different company bought"
        return {"kind": "deal", "company": get["company"], "acquired": get["acquired_company"]}, ""
    if not get["drug"]:
        return None, "no drug is named"
    named = {get["drug"].lower(), *(n.lower() for n in others)}
    missed = [n for n in drug_names(text) if n.lower() not in named]
    if missed:
        return None, f"the record also names {', '.join(missed)}"
    target = vocab.canonical(vocab.TARGETS, get["target"])
    indication = vocab.canonical(vocab.INDICATIONS, get["indication"])
    if not indication or indication not in vocab.find(vocab.INDICATIONS, text):
        return None, "the indication is not one the record states"
    if not target or target not in vocab.find(vocab.TARGETS, text):
        return None, "the target is not one the record states"
    stated = vocab.phases(get["phase"])
    if not stated or max(stated) not in vocab.phases(text):
        return None, "the phase is not one the record states"
    if not get["company"]:
        return None, "no company is named"
    return {"kind": "program", "drug": get["drug"], "other_names": others, "company": get["company"],
            "target": target, "indication": indication, "phase": max(stated)}, ""


def gateway(prompt: str) -> str:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                         "max_tokens": 160, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "user-agent": "drug-program-intel-pipeline"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"]


class State(TypedDict, total=False):
    text: str
    attempts: int
    record: dict | None
    reason: str
    reader: str
    down: bool


def build(chat):
    def model(s: State) -> State:
        prompt = s["text"] if not s.get("reason") else f"{s['text']}\n\nYour last answer was rejected: {s['reason']}."
        attempts = s.get("attempts", 0) + 1
        try:
            reply = chat(prompt)
            raw = json.loads(reply[reply.index("{"): reply.rindex("}") + 1])
        except (OSError, RuntimeError, KeyError):
            return {"attempts": attempts, "record": None, "reason": "model unavailable", "down": True}
        except ValueError:
            return {"attempts": attempts, "record": None, "reason": "reply was not JSON"}
        record, reason = verify(raw, s["text"])
        return {"attempts": attempts, "record": record, "reason": reason, "reader": "Language model"}

    def rules(s: State) -> State:
        record, reason = verify(read_rules(s["text"]), s["text"])
        why = f" (model: {s['reason']})" if s.get("reason") else ""
        return {"record": record, "reason": reason if not record else why.strip(" ()"), "reader": "Rules"}

    def after(s: State) -> str:
        if s.get("record"):
            return END
        return "model" if s["attempts"] < 2 and not s.get("down") else "rules"

    g = StateGraph(State)
    g.add_node("model", model)
    g.add_node("rules", rules)
    g.add_conditional_edges(START, lambda s: "model" if chat else "rules", ["model", "rules"])
    g.add_conditional_edges("model", after, ["model", "rules", END])
    g.add_edge("rules", END)
    return g.compile()


def extract(text: str, chat=None) -> State:
    return build(chat).invoke({"text": text})
