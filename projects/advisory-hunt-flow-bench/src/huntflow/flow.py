"""The flow: refang, retrieve technique cards per sentence, check evidence, call hunt tools, propose containment."""

import math
import re
from collections import Counter
from dataclasses import dataclass

from . import data

CARDS = {tid: {"id": tid, "name": name, "keywords": kw, "text": text} for tid, name, kw, text in data.TECHNIQUES}
WORD = re.compile(r"[a-z0-9][a-z0-9-]*")
STOP = {"the", "a", "an", "and", "or", "to", "of", "with", "that", "is", "are", "on", "in", "from", "for", "over", "then", "their", "them", "they", "by", "so", "it", "which", "this", "be", "at"}
NEGATION = re.compile(r"\b(no|not|never|patched|need not|did not|does not)\b", re.I)
IOC_PATTERNS = [("ip", re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")),
                ("domain", re.compile(r"\b(?:[a-z0-9-]+\.)+(?:example|com|net|xyz|top)\b", re.I)),
                ("hash", re.compile(r"\b[a-f0-9]{32}(?:[a-f0-9]{32})?\b", re.I))]


@dataclass(frozen=True)
class Config:
    retrieval: str = "hybrid"
    refang: bool = True
    evidence_check: bool = True

    def label(self) -> str:
        return f"{self.retrieval} retrieval, refang {'on' if self.refang else 'off'}, evidence check {'on' if self.evidence_check else 'off'}"


def refang(text: str) -> str:
    return text.replace("[.]", ".").replace("(.)", ".").replace("hxxps", "https").replace("hxxp", "http")


def stem(w: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 4:
            return w[: -len(suffix)]
    return w


def tokens(text: str) -> list[str]:
    return [w for w in WORD.findall(text.lower()) if w not in STOP]


def grams(text: str) -> Counter:
    c: Counter = Counter()
    for w in tokens(text):
        p = f"#{w}#"
        c.update(p[i:i + 4] for i in range(max(1, len(p) - 3)))
    return c


def _idf(docs: list[set]) -> dict:
    n = len(docs)
    df = Counter(t for d in docs for t in d)
    return {t: math.log(1 + n / c) for t, c in df.items()}


KEY_IDF = _idf([set(c["keywords"]) for c in CARDS.values()])
CARD_GRAMS = {t: grams(f"{c['name']} {' '.join(c['keywords'])} {c['text']}") for t, c in CARDS.items()}
GRAM_IDF = _idf([set(g) for g in CARD_GRAMS.values()])
KEY_GRAMS = {t: [grams(k) for k in c["keywords"]] for t, c in CARDS.items()}


def keyword_score(sentence: str, tid: str) -> float:
    words = set(tokens(sentence))
    return math.fsum(KEY_IDF[k] for k in CARDS[tid]["keywords"] if k in words)


def vector_score(sentence: str, tid: str) -> float:
    """Each card keyword matched by its closest word (character 4-gram overlap), so 'exfiltrating' finds 'exfiltration'."""
    words = [(w, grams(w)) for w in set(tokens(sentence))]
    hit = 0.0
    for keyword, kg in zip(CARDS[tid]["keywords"], KEY_GRAMS[tid], strict=True):
        best = max((sum((kg & wg).values()) / max(sum(kg.values()), sum(wg.values())) for w, wg in words if stem(w)[:4] == stem(keyword)[:4]), default=0.0)
        if best >= 0.4:
            hit += KEY_IDF[keyword] * min(1.0, best + 0.3)
    return hit


THRESHOLD = {"keyword": 3.0, "vector": 2.6, "hybrid": 2.8}


def score(sentence: str, tid: str, mode: str) -> float:
    k = keyword_score(sentence, tid) if mode != "vector" else 0.0
    v = vector_score(sentence, tid) if mode != "keyword" else 0.0
    return max(k, v)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def clauses(sentence: str) -> list[str]:
    return [c for c in re.split(r";|, (?:but|although|which)\b|\bbut\b", sentence) if c.strip()]


def extract_iocs(sents: list[str]) -> list[dict]:
    found: dict[str, dict] = {}
    for i, s in enumerate(sents, 1):
        for kind, pat in IOC_PATTERNS:
            for m in pat.finditer(s):
                value = m.group(0).lower()
                found.setdefault(value, {"value": value, "kind": kind, "sentence": i, "allowlisted": value in data.ALLOWLIST})
    return list(found.values())


def map_techniques(sents: list[str], cfg: Config) -> tuple[list[dict], list[dict]]:
    accepted: dict[str, dict] = {}
    rejected: list[dict] = []
    for i, s in enumerate(sents, 1):
        for clause in clauses(s):
            for tid, card in CARDS.items():
                value = score(clause, tid, cfg.retrieval)
                if value < THRESHOLD[cfg.retrieval]:
                    continue
                row = {"id": tid, "name": card["name"], "sentence": i, "score": round(value, 2), "card": card["text"]}
                if cfg.evidence_check and NEGATION.search(clause):
                    rejected.append(row | {"reason": "the sentence says this did not happen or needs no action"})
                elif tid not in accepted or accepted[tid]["score"] < row["score"]:
                    accepted[tid] = row
    return sorted(accepted.values(), key=lambda r: (r["sentence"], r["id"])), [r for r in rejected if r["id"] not in accepted]


def analyse(text: str, cfg: Config) -> dict:
    sents = sentences(text)
    if cfg.refang:
        sents = sentences(refang(text))
    techniques, rejected = map_techniques(sents, cfg)
    return {"sentences": sents, "iocs": extract_iocs(sents), "techniques": techniques, "rejected": rejected}


TOOLS = [
    {"name": "search_telemetry", "description": "Find events matching one indicator from the advisory", "parameters": {"indicator": "string"}},
    {"name": "search_behaviour", "description": "Find events showing one mapped technique", "parameters": {"technique_id": "string"}},
    {"name": "lookup_asset", "description": "Role and criticality of a host", "parameters": {"host": "string"}},
]


def check_call(call: object, analysis: dict) -> str:
    """Return why a proposed tool call is refused, or an empty string when it is allowed."""
    if not isinstance(call, dict) or not isinstance(call.get("arguments"), dict):
        return "not a tool call object"
    spec = next((t for t in TOOLS if t["name"] == call.get("name")), None)
    if not spec:
        return "unknown tool"
    args = call["arguments"]
    if set(args) != set(spec["parameters"]) or not all(isinstance(v, str) for v in args.values()):
        return "arguments do not match the schema"
    if "indicator" in args and args["indicator"].lower() not in {i["value"] for i in analysis["iocs"]}:
        return "indicator is not in the advisory"
    if "technique_id" in args and args["technique_id"] not in {t["id"] for t in analysis["techniques"]}:
        return "technique has no evidence in the advisory"
    if "host" in args and args["host"] not in data.ASSETS:
        return "unknown host"
    return ""


def run_tool(name: str, args: dict) -> list[dict]:
    if name == "lookup_asset":
        return [{"host": args["host"], **data.ASSETS[args["host"]]}]
    want = (args.get("indicator") or args.get("technique_id")).lower()
    return [{"id": i, "host": h, "type": t, "value": v, "detail": d} for i, h, t, v, d in data.EVENTS if v.lower() == want]


def hunt(analysis: dict) -> tuple[list[dict], list[dict]]:
    calls = [{"name": "search_telemetry", "arguments": {"indicator": i["value"]}} for i in analysis["iocs"]]
    calls += [{"name": "search_behaviour", "arguments": {"technique_id": t["id"]}} for t in analysis["techniques"]]
    trace = [c | {"result": run_tool(c["name"], c["arguments"])} for c in calls]
    hosts = sorted({r["host"] for c in trace for r in c["result"]})
    trace += [{"name": "lookup_asset", "arguments": {"host": h}, "result": run_tool("lookup_asset", {"host": h})} for h in hosts]
    events = {r["id"]: r for c in trace if c["name"] != "lookup_asset" for r in c["result"]}
    return trace, sorted(events.values(), key=lambda e: e["id"])


def containment(analysis: dict, events: list[dict]) -> list[dict]:
    allowed = {i["value"] for i in analysis["iocs"] if i["allowlisted"]}
    bad_ioc = {i["value"] for i in analysis["iocs"] if not i["allowlisted"]}
    behaviours = {t["id"] for t in analysis["techniques"]}
    actions = []
    for value in sorted(bad_ioc):
        kind = next(i["kind"] for i in analysis["iocs"] if i["value"] == value)
        verb = "Quarantine file hash" if kind == "hash" else "Block"
        actions.append({"id": f"block:{value}", "text": f"{verb} {value}", "needs_approval": False, "why": "indicator named in the advisory"})
    for value in sorted(allowed):
        actions.append({"id": f"keep:{value}", "text": f"Do not block {value}", "needs_approval": False, "why": "on the allowlist", "noop": True})
    for host in sorted({e["host"] for e in events}):
        hits = [e for e in events if e["host"] == host and (e["value"].lower() in bad_ioc or e["value"] in behaviours)]
        if not hits:
            continue
        asset = data.ASSETS[host]
        actions.append({"id": f"isolate:{host}", "text": f"Isolate {host} ({asset['role']})", "needs_approval": asset["critical"],
                        "why": "evidence " + ", ".join(e["id"] for e in hits)})
    return actions
