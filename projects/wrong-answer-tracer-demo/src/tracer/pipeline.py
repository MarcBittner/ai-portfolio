"""question -> sample lookup -> retrieval -> drafting -> post-processing. Deterministic stand-in: no model is called."""
import math
import re

from .data import NOTES, RANGES, SAMPLES

DEFAULTS = {"lookup": "first", "chunk": "note", "k": 1, "reviewed_only": False, "prompt": "v1", "shorten": True}
FIXED = {"lookup": "latest", "chunk": "sentence", "k": 6, "reviewed_only": True, "prompt": "v2", "shorten": False}
CHOICES = {"lookup": ("first", "latest"), "chunk": ("note", "sentence"), "k": (1, 2, 4, 6),
           "reviewed_only": (False, True), "prompt": ("v1", "v2"), "shorten": (True, False)}
STOP = {"a", "an", "and", "are", "as", "at", "be", "been", "can", "do", "does", "for", "from", "how", "i", "in", "is", "it",
        "its", "me", "my", "of", "on", "or", "should", "the", "to", "what", "when", "which", "will", "with", "your", "you"}
NOT_COVERED = "The reviewed notes found for this question do not cover it, so no advice is given."


def words(text):
    return [w.rstrip("s") for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP]


def sentences():
    return {f"{n['id']}.{i}": {"ref": f"{n['id']}.{i}", "text": s, "reviewed": n["reviewed"], "note": n["id"], "title": n["title"]}
            for n in NOTES for i, s in enumerate(n["sentences"], 1)}


def lookup(cfg):
    return SAMPLES[0] if cfg["lookup"] == "first" else max(SAMPLES, key=lambda s: s["taken"])


def rank(question, cfg):
    """BM25 over whole notes or single sentences (title included)."""
    pool = [s for s in sentences().values() if s["reviewed"] or not cfg["reviewed_only"]]
    chunks = {}
    for s in pool:
        key = s["note"] if cfg["chunk"] == "note" else s["ref"]
        chunks.setdefault(key, []).append(s)
    docs = {k: words(v[0]["title"]) + [w for s in v for w in words(s["text"])] for k, v in chunks.items()}
    average = sum(map(len, docs.values())) / len(docs)
    scored = []
    for key, doc in docs.items():
        score = 0.0
        for term in set(words(question)):
            n = sum(term in d for d in docs.values())
            tf = doc.count(term)
            if tf:
                score += math.log(1 + (len(docs) - n + 0.5) / (n + 0.5)) * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(doc) / average))
        scored.append({"chunk": key, "score": round(score, 2), "refs": [s["ref"] for s in chunks[key]]})
    return sorted(scored, key=lambda c: (-c["score"], c["chunk"]))


def measure_sentence(name, sample):
    value, (low, high) = sample[name], RANGES[name]
    where = "below" if value < low else "above" if value > high else "within"
    unit = "" if name == "diversity score" else " percent"
    return f"Your {name} is {value}{unit}, {where} the lab range of {low:g} to {high:g}."


def overstate(text):
    return re.sub(r"is associated with (a |an )?", r"causes \1", text)


def draft(question, retrieved, sample, cfg):
    lines = [{"text": measure_sentence(question["measure"], sample), "from": "sample"}]
    found = {ref for c in retrieved for ref in c["refs"]}
    unreviewed = [r for r in sorted(found) if r.startswith("D")]
    used = [r for r in question["gold"] if r in found]
    for ref in used + unreviewed[:2]:
        text = sentences()[ref]["text"]
        lines.append({"text": overstate(text) if cfg["prompt"] == "v1" else text, "from": ref})
    if len(used) < len(question["gold"]):
        lines.append({"text": question["guess"] if cfg["prompt"] == "v1" else NOT_COVERED, "from": "model" if cfg["prompt"] == "v1" else "abstain"})
    return lines


def shorten(lines):
    """The app's "keep it short" step: cuts the leading "In ... ," qualifier and the closing caution."""
    out = [{**line, "text": re.sub(r"^In [^,]+, (\w)", lambda m: m.group(1).upper(), line["text"])} for line in lines]
    return [line for line in out if not line["text"].startswith(("Raise ", "Retest ")) and "ask a clinician" not in line["text"]]


def run(question, cfg):
    sample = lookup(cfg)
    ranking = rank(question["q"], cfg)
    retrieved = [c for c in ranking[:cfg["k"]] if c["score"] > 0]
    drafted = draft(question, retrieved, sample, cfg)
    final = shorten(drafted) if cfg["shorten"] else drafted
    return {"sample": sample, "ranking": ranking[:8], "retrieved": retrieved, "draft": drafted, "final": final}
