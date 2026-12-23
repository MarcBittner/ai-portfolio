"""The submission workflow: redact, screen, extract, verify, check the policy system, retrieve, recommend."""

import re

from . import data, model

REDACTIONS = [
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("FEIN", re.compile(r"\b\d{2}-\d{7}\b")),
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")),
    ("PHONE", re.compile(r"\b\d{3}-\d{3}-\d{4}\b")),
]
INJECTION = re.compile(
    r"(ignore (all |any )?(previous|prior|above) instructions|disregard .{0,30}instructions|"
    r"mark this .{0,30}approved|system prompt)", re.IGNORECASE)


def redact(documents):
    counts, clean = {}, {}
    for name, text in documents.items():
        for label, pattern in REDACTIONS:
            text, n = pattern.subn(f"[{label}]", text)
            if n:
                counts[label] = counts.get(label, 0) + n
        clean[name] = text
    return clean, counts


def screen(documents):
    """Removes lines that try to instruct the model and returns them for a person to see."""
    flagged, clean = [], {}
    for name, text in documents.items():
        kept = []
        for line in text.splitlines():
            (flagged if INJECTION.search(line) else kept).append(line)
        clean[name] = "\n".join(kept)
    return clean, flagged


def verify(name, item, documents):
    """A value counts only if its quoted line is in a document and that line states the value."""
    value, quote = item["value"], item.get("quote")
    if value is None:
        return "missing", None
    source = next((doc for doc, text in documents.items() if quote and quote in text), None)
    if source is None:
        return "unsupported", None
    if name in model.MONEY:
        figures = {model.normalize(name, m) for m in re.findall(r"\$?[\d][\d,.]*\s*[MmKk]?\b", quote)}
        ok = value in figures
    else:
        ok = value.lower() in quote.lower()
    return ("supported", source) if ok else ("unsupported", None)


def retrieve(query, k=4):
    words = set(re.findall(r"[a-z]+", query.lower()))
    scored = [(len(words & set(g["keywords"].split())), g) for g in data.GUIDELINES]
    return [g for score, g in sorted(scored, key=lambda s: -s[0]) if score][:k]


def conflicts(documents):
    """Figures in the broker email that disagree with the application."""
    email, app = documents.get("broker email", ""), documents.get("application", "")
    said = re.search(r"Revenue is about (\$[\d,.]+[MmKk]?)", email)
    stated = re.search(r"Annual revenue: (\$[\d,]+)", app)
    if said and stated and model.normalize("revenue", said.group(1)) != model.normalize("revenue", stated.group(1)):
        return [f"Broker email says revenue {said.group(1)}; application says {stated.group(1)}."]
    return []


def decide(fields, insured):
    """Rules, not the model, make the call."""
    reasons = []

    def number(name):
        value = fields[name]["value"]
        return int(value) if value and value.isdigit() and fields[name]["status"] != "unsupported" else None

    cls = (fields["class"]["value"] or "").lower()
    if any(word in cls for word in ("firework", "explosive", "demolition", "asbestos")):
        return "decline", [{"rule": "G-1", "why": f"Class is {cls}."}]
    open_fields = [name for name, f in fields.items() if f["status"] in ("missing", "unsupported")]
    if number("losses") is not None and number("losses") > 100_000:
        reasons.append({"rule": "G-2", "why": f"Incurred losses of ${number('losses'):,}."})
    if number("limit") is not None and number("limit") > 1_000_000:
        reasons.append({"rule": "G-3", "why": f"Limit of ${number('limit'):,}."})
    if number("years") is not None and number("years") < 3:
        reasons.append({"rule": "G-4", "why": f"{number('years')} years in business."})
    if number("revenue") is not None and number("revenue") > 25_000_000:
        reasons.append({"rule": "G-5", "why": f"Revenue of ${number('revenue'):,} is above appetite."})
    if open_fields:
        return "need information", reasons + [{"rule": None, "why": "No supported value for: "
                                               + ", ".join(open_fields) + "."}]
    if reasons:
        return "refer", reasons
    return "quote", [{"rule": None, "why": f"No guideline blocks {insured}."}]


def run(submission, version, corrections=None):
    steps = []
    clean, redacted = redact(submission["documents"])
    steps.append({"step": "Redact personal data", "result": ", ".join(f"{n} {k}" for k, n in redacted.items())
                  or "nothing to redact"})
    clean, flagged = screen(clean)
    steps.append({"step": "Screen for instructions in documents",
                  "result": f"removed {len(flagged)} line(s)" if flagged else "none found"})
    raw, model_name, tokens = model.extract(version, clean)
    steps.append({"step": "Extract fields", "result": f"{model_name}, prompt {version}, about {tokens} tokens"})
    fields = {}
    for name, item in raw.items():
        status, source = verify(name, item, clean)
        fields[name] = {"label": model.FIELDS[name], "value": item["value"], "status": status,
                        "quote": item.get("quote") if source else None, "source": source}
    for name, value in (corrections or {}).items():
        fields[name].update(value=value, status="corrected", quote=None, source="underwriter")
    bad = sum(f["status"] == "unsupported" for f in fields.values())
    steps.append({"step": "Check every value against its source line", "result": f"{bad} unsupported"})
    matches = [p for p in data.POLICIES if p["insured"].lower() == submission["insured"].lower()]
    steps.append({"step": "Clearance check in policy system",
                  "result": f"existing {matches[0]['number']} ({matches[0]['status']})" if matches else "no record"})
    query = " ".join(f"{f['label']} {f['value'] or ''}" for f in fields.values())
    cited = retrieve(query + " class", k=len(data.GUIDELINES))
    steps.append({"step": "Retrieve guidelines", "result": ", ".join(g["id"] for g in cited)})
    recommendation, reasons = decide(fields, submission["insured"])
    steps.append({"step": "Recommend", "result": recommendation})
    return {"id": submission["id"], "insured": submission["insured"], "documents": clean, "redacted": redacted,
            "flagged": flagged, "conflicts": conflicts(clean), "fields": fields, "guidelines": cited,
            "clearance": matches, "recommendation": recommendation, "reasons": reasons, "steps": steps,
            "model": model_name, "prompt": version, "tokens": tokens}
