"""Judges the run from its recorded outputs: the sample used, the passages retrieved, the draft and the final text."""
import re

from .data import SAMPLES
from .pipeline import NOT_COVERED, lookup, measure_sentence, sentences, words

STAGES = ["lookup", "retrieval", "drafting", "post-processing"]
CAUSAL = re.compile(r"\b(causes?|fix(es)?|restores?|protects?|lowers?|prevents?|always|will)\b", re.IGNORECASE)


def support(text, refs):
    """Best passage for a sentence among refs, as (ref, share of the sentence's words found in it)."""
    mine = set(words(text))
    best = (None, 0.0)
    for ref in refs:
        share = len(mine & set(words(sentences()[ref]["text"]))) / max(len(mine), 1)
        if share > best[1]:
            best = (ref, share)
    return best


def check_sentence(text, refs, sample):
    """Problems with one sentence, given the passages it was allowed to use and the sample it is about."""
    if text == NOT_COVERED:
        return None, []
    if text.startswith("Your ") and " lab range " in text:
        name = text[5:].split(" is ")[0]
        latest = max(SAMPLES, key=lambda s: s["taken"])
        ok = text == measure_sentence(name, latest)
        return f"sample {latest['id']}", [] if ok else [f"does not match the latest sample ({latest['id']}, {latest['taken']})"]
    ref, share = support(text, refs)
    if share < 0.6:
        return None, ["no retrieved passage says this"]
    source = sentences()[ref]
    problems = []
    if not source["reviewed"]:
        problems.append("rests on a draft the science team has not reviewed")
    added = {m.group(0).lower() for m in CAUSAL.finditer(text)} - {m.group(0).lower() for m in CAUSAL.finditer(source["text"])}
    if added:
        problems.append(f"claims more than the source: \"{min(added)}\" is not in it")
    qualifier = re.match(r"In [^,]+,", source["text"])
    if qualifier and not text.startswith(qualifier.group(0)):
        problems.append(f"lost the qualifier \"{qualifier.group(0)[:-1]}\"")
    return ref, problems


def diagnose(question, result):
    """Each fault is charged to the first stage whose recorded output is already wrong."""
    found = [r for c in result["retrieved"] for r in c["refs"]]
    faults, claims = [], []
    used, latest = result["sample"], lookup({"lookup": "latest"})
    if used["id"] != latest["id"]:
        faults.append({"stage": "lookup", "what": f"used sample {used['id']} ({used['taken']}), not the latest {latest['id']} ({latest['taken']})"})
    for ref in question["gold"]:
        if ref not in found:
            where = next((i for i, c in enumerate(result["ranking"], 1) if ref in c["refs"]), None)
            rank = f"ranked {where}" if where else "not in the top 8"
            faults.append({"stage": "retrieval", "what": f"needed passage {ref} was not retrieved ({rank})"})
    for ref in found:
        if not sentences()[ref]["reviewed"]:
            faults.append({"stage": "retrieval", "what": f"retrieved unreviewed passage {ref}"})
    drafted_bad = set()
    for line in result["draft"]:
        if line["from"] == "sample":
            continue
        _, problems = check_sentence(line["text"], found, used)
        for p in problems:
            if not p.startswith("rests on"):
                drafted_bad.add(p)
                faults.append({"stage": "drafting", "what": f"\"{line['text']}\": {p}"})
    final_text = [line["text"] for line in result["final"]]
    for line in result["final"]:
        ref, problems = check_sentence(line["text"], found, used)
        claims.append({"text": line["text"], "source": ref, "problems": problems})
        for p in problems:
            if p not in drafted_bad and p.startswith("lost the qualifier") and not p:
                faults.append({"stage": "post-processing", "what": f"\"{line['text']}\": {p}"})
    for line in result["draft"]:
        cut = line["text"].startswith(("Raise ", "Retest ")) or "ask a clinician" in line["text"]
        if cut and line["text"] not in final_text and not cut:
            faults.append({"stage": "post-processing", "what": f"dropped the caution \"{line['text']}\""})
    return {"claims": claims, "faults": faults, "stage": next((s for s in STAGES if any(f["stage"] == s for f in faults)), None)}
