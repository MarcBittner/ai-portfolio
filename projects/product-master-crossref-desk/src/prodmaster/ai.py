"""The model suggests a category and attributes; code decides what survives; a steward approves."""
import json
import os
import re
import urllib.request

from . import rules

SYSTEM = ('You classify plumbing, waterworks and HVAC supplier items. Reply with JSON only: '
          '{"category": the number of one category, "attributes": {"size": "", "material": "", "connection": ""}}. '
          "Copy attribute text exactly as written in the description; leave out what is not there.")

# Trade abbreviations spelled out before the model reads the line.
ABBREVIATIONS = {"PRV": "pressure reducing valve", "DIEL": "dielectric", "UN": "union", "BV": "ball valve",
                 "GV": "gate valve", "VLV": "valve", "RW": "resilient wedge", "ELL": "elbow", "WH": "water heater",
                 "HPWH": "heat pump water heater", "PTFE": "PTFE thread seal", "CU": "copper", "BRS": "brass"}


def expand(description: str) -> str:
    return re.sub(r"[A-Z]+", lambda m: ABBREVIATIONS.get(m[0], m[0]), description.upper())


# Cryptic descriptions with a hand label, to score the model.
EVAL = [
    ("PRV 3/4 BRS FIP 25-75 ADJ", "Plumbing > Valves > Pressure reducing valves"),
    ("DIEL UN 3/4 FIP X CXC", "Plumbing > Fittings > Unions"),
    ("WHT TAPE 1/2 X 520 PTFE", "Plumbing > Supplies > Thread seal tape"),
    ("CU STREET 90 1/2 FTGXC", "Plumbing > Fittings > Elbows"),
    ("6 NRS RW VLV FLG DI", "Waterworks > Valves > Gate valves"),
    ("HPWH 80G 240V", "Plumbing > Water heaters > Tank water heaters"),
]


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 120, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "product-master-desk"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def keyword_guess(description: str) -> str:
    words = set(re.findall(r"[a-z]{2,}", description.lower()))
    initials = {name: "".join(w[0] for w in name.split(">")[-1].split()).lower() for name in rules.TAXONOMY}
    return max(rules.TAXONOMY, key=lambda n: len(words & set(re.findall(r"[a-z]{2,}", n.lower())))
               + (initials[n].rstrip("s") in words))


def guard(reply: str, descriptions: list[str]) -> tuple[str | None, dict[str, str], list[str]]:
    """A category must be in the taxonomy; an attribute must be quoted from the source and be an allowed value."""
    try:
        parsed = json.loads(reply[reply.index("{"):reply.rindex("}") + 1])
        name = parsed.get("category")
        names = list(rules.TAXONOMY)
        if str(name).strip().isdigit() and 0 < int(name) <= len(names):
            name = names[int(name) - 1]
        proposed = dict(parsed.get("attributes") or {})
    except (ValueError, TypeError, AttributeError):
        return None, {}, ["reply was not valid JSON"]
    dropped = []
    if name not in rules.TAXONOMY:
        dropped.append(f"category '{name}' is not in the taxonomy")
        name = None
    text = " ".join(descriptions).upper()
    kept = {}
    for field, value in proposed.items():
        if field not in ("size", "material", "connection") or not isinstance(value, str) or not value.strip():
            continue
        value = value.strip()
        if not re.search(rf"(?<![A-Z0-9/]){re.escape(value.upper())}(?![A-Z0-9/])", text):
            dropped.append(f"{field} '{value}' is not in any source description")
            continue
        if field == "size":
            size = re.fullmatch(r'(\d+/\d+|\d+)\s?(?:"|IN)?', value.upper())
            canonical = f"{size[1]} in" if size else None
        else:
            canonical = next((v for p, v in rules.FIELDS[field].items() if re.fullmatch(p, value.upper())), None)
        if canonical:
            kept[field] = canonical
        else:
            dropped.append(f"{field} '{value}' is not an allowed value")
    return name, kept, dropped


def suggest(descriptions: list[str], visitor: str = "", chat=gateway) -> dict:
    menu = "\n".join(f"{n} {name.split(' > ', 1)[1]}" for n, name in enumerate(rules.TAXONOMY, 1))
    prompt = (f"Categories:\n{menu}\nDescription as received: {' / '.join(descriptions)}\n"
              f"Spelled out: {' / '.join(map(expand, descriptions))}")
    dropped, source = [], "Keyword guess (no model)"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            reply, label = chat(SYSTEM, prompt, visitor)
            name, attrs, dropped = guard(reply, descriptions)
            if name:
                return {"category": name, "attributes": attrs, "dropped": dropped, "source": label}
            source = "Keyword guess (model answer rejected)"
        except (OSError, RuntimeError, KeyError, ValueError, IndexError):
            dropped = ["model unavailable"]
    return {"category": keyword_guess(" ".join(map(expand, descriptions))), "attributes": {}, "dropped": dropped,
            "source": source}


def evaluate(visitor: str = "", chat=gateway) -> dict:
    cases = []
    for description, expected in EVAL:
        s = suggest([description], visitor, chat)
        cases.append({"description": description, "expected": expected, "got": s["category"], "source": s["source"],
                      "correct": s["category"] == expected, "rule_got": rules.category([description])})
    return {"cases": cases, "correct": sum(c["correct"] for c in cases),
            "rules_correct": sum(c["rule_got"] == c["expected"] for c in cases), "total": len(cases)}
