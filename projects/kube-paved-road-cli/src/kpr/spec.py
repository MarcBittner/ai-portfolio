"""Service request -> spec. Rules read what they can; the model may fill gaps, each field with a quote."""
import re
from dataclasses import asdict, dataclass

from kpr import gateway
from kpr.platform import TEAMS


@dataclass
class Spec:
    name: str = "new-service"
    team: str = "growth"
    availability: float = 99.9
    replicas: int | None = None
    cpu: float = 1.0
    memory_gb: float = 2.0
    gpus: int = 0
    peak_rps: int = 100
    exposure: str = "internal"
    data: str = "internal"
    privileged: bool = False
    host_path: bool = False
    secrets: str = "none"
    image_tag: str = "pinned"

    def dict(self) -> dict:
        return asdict(self)


def _num(s: str) -> float:
    s = s.lower().replace(",", "")
    return float(s[:-1]) * 1000 if s.endswith("k") else float(s)


# field, pattern, value from match
RULES = [
    ("name", r"\b(?:called|named|service)\s+([a-z][a-z0-9]+(?:-[a-z0-9]+)+)", lambda m: m[1]),
    ("team", r"\b(" + "|".join(TEAMS) + r")\b(?:\s+team)?", lambda m: m[1]),
    ("availability", r"\b(99\.99|99\.95|99\.9|99\.5)\s*%?", lambda m: float(m[1])),
    ("replicas", r"\b(\d+)\s+(?:replicas?|pods?|cop(?:y|ies)|instances?)\b", lambda m: int(m[1])),
    ("replicas", r"\b(?:a single|just one|only one)\s+(?:replica|pod|copy|instance)\b", lambda m: 1),
    ("cpu", r"\b(\d+(?:\.\d+)?)\s*(?:v?cpus?|cores?)\b", lambda m: float(m[1])),
    ("memory_gb", r"\b(\d+(?:\.\d+)?)\s*(?:gb|gib|g)\b(?:\s+(?:of\s+)?(?:ram|memory))?", lambda m: float(m[1])),
    ("gpus", r"\b(\d+)\s*gpus?\b", lambda m: int(m[1])),
    ("peak_rps", r"\b(\d[\d,]*k?)\s*(?:rps|qps|requests?\s*(?:per|/|a)\s*s(?:ec(?:ond)?)?)\b", lambda m: int(_num(m[1]))),
    ("exposure", r"\b(public(?:ly)?|internet[- ]facing|from the internet|mobile apps? (?:call|hit)s?)\b", lambda m: "public"),
    ("exposure", r"\b(internal(?:ly)? only|internal only|only (?:other )?internal|cluster[- ]internal)\b", lambda m: "internal"),
    ("data", r"\b(card (?:data|numbers?)|payments?|pii|email addresses|personal data|health data)\b", lambda m: "sensitive"),
    ("privileged", r"\b(privileged|as root|root access)\b", lambda m: True),
    ("host_path", r"\b(host ?path|host(?:'s)? (?:disk|filesystem)|docker socket)\b", lambda m: True),
    ("secrets", r"\b((?:api )?(?:key|token|password)s? (?:in|as) (?:an? )?env(?:ironment)?(?: var(?:iable)?)?s?)\b", lambda m: "env"),
    ("secrets", r"\b(secrets? manager|vault)\b", lambda m: "manager"),
    ("image_tag", r"(:latest\b|\blatest tag\b|\blatest image\b)", lambda m: "latest"),
]


def parse(text: str) -> tuple[Spec, dict]:
    spec, found = Spec(), {}
    for field, pat, val in RULES:
        if field in found:
            continue
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            v = val(m)
            v = v.lower() if isinstance(v, str) else v
            setattr(spec, field, v)
            found[field] = {"value": v, "source": "rules", "quote": m[0].strip()}
    return spec, found


EXTRACT_SYSTEM = (
    "Read the service request. For each fact it states, write one line: field | value | exact words copied "
    "from the request. Fields: name, team, peak_rps, cpu, memory_gb, gpus, replicas, exposure (public or "
    "internal), data (sensitive or internal). Skip facts it does not state. No other text."
)

NUMERIC = {"peak_rps": (int, 1, 200_000), "cpu": (float, 0.1, 64), "memory_gb": (float, 0.25, 512),
           "gpus": (int, 0, 64), "replicas": (int, 1, 500)}
CHOICES = {"exposure": ("public", "internal"), "data": ("sensitive", "internal"), "team": tuple(TEAMS)}


def _coerce(field: str, raw: str, quote: str):
    if field in NUMERIC:
        kind, lo, hi = NUMERIC[field]
        try:
            v = kind(_num(raw))
        except ValueError:
            return None
        # the number must be in the quoted words, not just in range
        nums = [_num(n) for n in re.findall(r"\d[\d,]*(?:\.\d+)?k?", quote)]
        return v if lo <= v <= hi and float(v) in nums else None
    raw = raw.strip().lower()
    if field in CHOICES:
        return raw if raw in CHOICES[field] else None
    if field == "name":
        return raw if re.fullmatch(r"[a-z][a-z0-9-]{2,40}", raw) and raw in quote.lower() else None
    return None


def merge_model(text: str, spec: Spec, found: dict, reply: str) -> list[dict]:
    """Apply model lines to fields the rules missed. Returns what happened to every line."""
    log = []
    for line in reply.splitlines():
        parts = [p.strip().strip('"`*') for p in line.split("|")]
        if len(parts) != 3:
            continue
        field, raw, quote = parts[0].lower().lstrip("- "), parts[1], parts[2]
        entry = {"field": field, "value": raw, "quote": quote}
        v = _coerce(field, raw, quote) if field in NUMERIC or field in CHOICES or field == "name" else None
        if not quote or quote.lower() not in text.lower():
            entry["verdict"] = "rejected: quote is not in the request"
        elif v is None:
            entry["verdict"] = "rejected: value not allowed or not in the quote"
        elif field in found:
            entry["verdict"] = "agrees with rules" if found[field]["value"] == v else "ignored: rules already read this field"
        else:
            setattr(spec, field, v)
            found[field] = {"value": v, "source": "model", "quote": quote}
            entry["verdict"] = "accepted"
        log.append(entry)
    return log


def read_request(text: str, use_model: bool, visitor: str = "") -> dict:
    spec, found = parse(text)
    model = {"used": False}
    if use_model:
        try:
            reply, tier, label = gateway.chat(EXTRACT_SYSTEM, text, visitor, max_tokens=160)
            model = {"used": True, "tier": tier, "label": label, "log": merge_model(text, spec, found, reply)}
        except gateway.GatewayError as e:
            model = {"used": False, "error": str(e)}
    return {"spec": spec, "found": found, "model": model}
