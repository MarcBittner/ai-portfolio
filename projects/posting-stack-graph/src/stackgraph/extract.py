"""Technology and project extraction. Rules reject look-alike phrases; model claims must quote the post."""

from __future__ import annotations

import json
import re

TECH = {
    "Python": [r"Python"],
    "TypeScript": [r"TypeScript"],
    "Go": [r"Golang", r"Go"],
    "React": [r"React(?:\.js|JS)?"],
    "FastAPI": [r"FastAPI"],
    "PostgreSQL": [r"PostgreSQL", r"Postgres", r"psql"],
    "Snowflake": [r"Snowflake"],
    "Spark": [r"(?:Apache |Py)?Spark"],
    "Kubernetes": [r"Kubernetes", r"K8s"],
    "AWS": [r"AWS", r"Amazon Web Services"],
    "GCP": [r"GCP", r"Google Cloud(?: Platform)?"],
    "Cloud Run": [r"Cloud Run"],
    "PyTorch": [r"PyTorch"],
    "vLLM": [r"vLLM"],
    "Prefect": [r"Prefect"],
    "Salesforce": [r"Salesforce", r"SFDC"],
}

# (technology, pattern, reason): a hit that overlaps one of these is an ordinary English phrase.
LOOKALIKES = [
    ("Go", r"\bGo[- ]to[- ](?:market|person)\b", "'go-to-market' is a business term, not the Go language"),
    ("Go", r"\bGo (?:above|beyond|further|ahead)\b", "'Go above and beyond' is a verb"),
    ("React", r"\bReact (?:quickly|calmly|to)\b", "'react to' is a verb"),
    ("Spark", r"\bSpark (?:joy|ideas|conversations|curiosity)\b", "'spark ideas' is a verb"),
    ("Snowflake", r"\bSnowflake (?:schema)\b", "'snowflake schema' is a modelling pattern, not the warehouse"),
]

SIGNALS = {
    "genai": ("GenAI initiative", [r"generative AI", r"GenAI", r"LLM[- ](?:powered|based) \w+", r"retrieval[- ]augmented \w+"]),
    "cloud_migration": ("Cloud migration", [r"(?:migrat\w+|moving) [^.]{0,60}?\b(?:to (?:the )?cloud|to AWS|to GCP|to Google Cloud)"]),
    "data_platform": ("Data platform rebuild", [r"(?:rebuild\w*|replac\w+) [^.]{0,40}?data (?:platform|warehouse|pipeline)s?"]),
}

# Case-sensitive for names that collide with English words.
_CASED = {"Go", "React", "Spark"}
_TECH_RE = {
    name: re.compile(r"(?<![\w-])(?:" + "|".join(alts) + r")(?![\w])", 0 if name in _CASED else re.I) for name, alts in TECH.items()
}


def technologies(text: str) -> tuple[list[dict], list[dict]]:
    found = []
    traps = [(tech, m, why) for tech, pat, why in LOOKALIKES for m in re.finditer(pat, text, re.I)]
    rejected = [{"name": t, "as_written": m.group(0), "start": m.start(), "end": m.end(), "reason": why} for t, m, why in traps]
    for name, rx in _TECH_RE.items():
        for m in rx.finditer(text):
            if not any(t == name and x.start() < m.end() and m.start() < x.end() for t, x, _ in traps):
                found.append({"name": name, "as_written": m.group(0), "start": m.start(), "end": m.end()})
                break
    return sorted(found, key=lambda h: h["start"]), sorted(rejected, key=lambda h: h["start"])


def signals(text: str) -> list[dict]:
    out = []
    for key, (label, pats) in SIGNALS.items():
        for pat in pats:
            m = re.search(pat, text, re.I)
            if m:
                out.append({"kind": key, "label": label, "as_written": m.group(0), "start": m.start(), "end": m.end()})
                break
    return out


PROMPT = (
    "Extract from the job post the technologies the company uses and any projects it is running. Reply with JSON only. "
    "Every item needs a quote: the exact words from the post that prove it, never empty. At most 8 technologies and 3 projects.\n"
    "Example post: We run Kafka and we are rewriting our billing service.\n"
    'Example reply: {"technologies":[{"name":"Kafka","quote":"We run Kafka"}],'
    '"projects":[{"name":"Billing rewrite","quote":"rewriting our billing service"}]}'
)


def parse_reply(reply: str) -> dict:
    start, end = reply.find("{"), reply.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON in reply")
    data = json.loads(reply[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("reply is not an object")
    return data


def verify(data: dict, text: str) -> tuple[list[dict], list[dict]]:
    """Keep a claim only if its quote is in the post, names the thing claimed, and is not a look-alike."""
    kept, dropped = [], []
    _, lookalikes = technologies(text)
    low = text.lower()
    for group in ("technologies", "projects"):
        items = data.get(group)
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            name, quote = str(item.get("name", "")).strip(), str(item.get("quote", "")).strip()
            if not name:
                continue
            claim = {"type": group, "name": name, "quote": quote}
            at = low.find(quote.lower()) if quote else -1
            canonical = next((t for t, rx in _TECH_RE.items() if rx.fullmatch(name) or t.lower() == name.lower()), None)
            if at < 0:
                dropped.append({**claim, "reason": "quote is not in the post" if quote else "no quote given"})
            elif group == "technologies" and (
                trap := next((r for r in lookalikes if r["name"] == canonical and r["start"] < at + len(quote) and at < r["end"]), None)
            ):
                dropped.append({**claim, "reason": trap["reason"]})
            elif group == "technologies" and not (_TECH_RE[canonical].search(quote) if canonical else name.lower() in quote.lower()):
                dropped.append({**claim, "reason": "quote does not mention it"})
            else:
                kept.append({**claim, "name": canonical or name, "known": group == "projects" or canonical is not None})
    return kept, dropped
