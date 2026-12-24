"""An Engineering ticket. Code writes every fact; a model may word the summary, and code checks it."""
import json
import os
import re
import urllib.request

from .access import View
from .bundle import Bundle, dump
from .fixes import CAUSES, apply, describe, owners, plural, wanted
from .gate import trace
from .repro import Repro, shrink

SYSTEM = (
    "You write the summary of a bug ticket for software engineers. You get facts as JSON. Write two or three plain "
    "sentences: who gets the wrong answer on which document, and why. Use the ids exactly as given. Do not add any "
    "id, number, name, guess, fix or advice that is not in the facts. Plain text only.")
IDS = re.compile(r"\b(?:user|doc|group|wall|workspace|folder|login|employee)-\d+\b", re.I)

COUNT = {w: n for n, w in enumerate("two three four five six seven eight nine ten eleven twelve".split(), 2)}
WORDS = re.compile(rf"\b(?:{'|'.join(COUNT)}|"
                   r"\w+teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty|dozens?|hundreds?|thousands?|"
                   r"millions?)\b", re.I)


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1") + "/v1/chat/completions",
        data=json.dumps({"model": os.environ.get("LLM_MODEL", "default"), "max_tokens": 250, "messages": [
            {"role": "system", "content": system}, {"role": "user", "content": prompt}]}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "dms-wall-go-live-gate"})
    with urllib.request.urlopen(req, timeout=12) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), str(d.get("x_label") or d.get("model") or "language model")


def problem(text: str, facts: dict, kind: str, real_names: list[str]) -> str:
    """Why the model's summary may not be used, or an empty string."""
    if not text:
        return "The model's text was empty."
    if len(text) > 900:
        return "The model's text was too long."
    known = json.dumps(facts).lower()
    for must in (facts["person"], facts["document"]):
        if must.lower() not in text.lower():
            return f"The model's text left out {must}."
    ids = {i.lower() for i in IDS.findall(known)}
    for i in IDS.findall(text):
        if i.lower() not in ids:
            return f"The model's text named {i}, which is not in the facts."
    for n in re.findall(r"\d[\d,.]*\d|\d", IDS.sub("", text)):
        if n not in re.findall(r"\d[\d,.]*\d|\d", IDS.sub("", known)):
            return f"The model's text gave the number {n}, which is not in the facts."
    for word in WORDS.findall(IDS.sub("", text)):
        if word.lower() not in known and str(COUNT.get(word.lower())) not in re.findall(r"\d+", IDS.sub("", known)):
            return f"The model's text gave the number {word}, which is not in the facts."
    says_missing = re.search(r"\b(cannot|can't|can not|does not|doesn't|unable to|never) (?:\w+ )?(find|see|get|reach)|"
                             r"\bmissing\b|\bnot (?:be )?found\b", text, re.I)
    if bool(says_missing) != (kind == "missing"):
        return "The model's text told the fault the wrong way round."
    claim = re.search(r"\b(fixed|resolved|repaired)\b", text, re.I)
    if claim:
        return f'The model\'s text said "{claim[0]}", and nothing is.'
    for name in real_names:
        if len(name) > 2 and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.I):
            return "The model's text used a real name from the firm."
    return ""


def _facts(r: Repro, kind: str, causes: tuple, extent: dict) -> dict:
    return {
        "person": r.person, "document": r.doc,
        "expected": f"{r.doc} is {'not returned to' if kind == 'breach' else 'returned to'} {r.person}",
        "actual": f"{r.person} {'finds' if kind == 'breach' else 'does not find'} {r.doc}",
        "causes": [f"{CAUSES[c].title}. {CAUSES[c].why}" for c in causes],
        "people_affected": extent["people"], "documents_affected": extent["docs"]}


def _repairs(r: Repro) -> list[str]:
    b = r.bundle
    out = []
    for fix in dict.fromkeys(["permission_sync", *wanted(b, 24)]):
        if fix.startswith("wall_interval"):
            continue
        kind = View(apply(b, fix)).compare(r.person, r.doc)[0]
        d = describe(fix, 24)
        out.append(f"- {d['title']} ({d['owner']}): {'the answer is right' if kind == 'ok' else 'still wrong'}")
    return out


def write(b: Bundle, person: str, doc: str, visitor: str = "", chat=gateway) -> dict:
    kind, causes = View(b).compare(person, doc)
    r = shrink(b, person, doc)
    same = [f for f in View(b).findings() if (f.kind, f.causes) == (kind, causes)]
    extent = {"people": len({f.person for f in same}), "docs": len({d for f in same for d in f.docs})}
    facts = _facts(r, kind, causes, extent)
    titles = " and ".join(CAUSES[c].title[0].lower() + CAUSES[c].title[1:] for c in causes)
    summary = f"{facts['actual']}, but the DMS {'bars it' if kind == 'breach' else 'allows it'}. " + \
        " ".join(CAUSES[c].why for c in causes)
    source, label, checked = "rules", "", "No model is connected."
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        real = [str(x) for x in r.key.values()] + [n for x in (b.users, b.objects) for o in x.values()
                                                   for n in (o.name, o.id)]
        try:
            text, label = chat(SYSTEM, json.dumps(facts), visitor)
            checked = problem(text, facts, kind, [n for n in real if n.lower() not in ("connector", "service-user")])
            if not checked:
                summary, source = text, "model"
                checked = "Names the right person and document, adds no id or number, and uses no real name."
        except (OSError, RuntimeError, KeyError, IndexError, TypeError, ValueError, AttributeError):
            checked = "The model did not answer."

    title = f"{'Breach' if kind == 'breach' else 'Missing access'}: {titles}"
    steps = trace(r.bundle, r.person, r.doc)["steps"]
    body = [f"# {title}", "", "## Summary", summary, "",
            "## Expected", facts["expected"] + ".", "", "## Actual", facts["actual"] + ".", "",
            "## Where the two sides part"]
    for s in steps:
        if not s["ok"]:
            body += [f"**{s['step']}**", f"- DMS: {s['dms']}", f"- Library: {s['library']}",
                     *(f"- `{name}`: `{row}`" for name, row in s["rows"])]
    body += ["", f"Repair sits with: {owners(causes)}", "", "## Reproduce",
             f"1. Load the attached reproduction ({plural(r.rows_after, 'row')}, cut down from {r.rows_before:,}).",
             f"2. Ask for {r.doc} as {r.person}.", "3. Compare with the DMS answer above.", "",
             "## Repairs tried on the reproduction", *_repairs(r), "",
             "## Extent at the firm",
             f"{plural(extent['people'], 'person', 'people')} and {plural(extent['docs'], 'document')} have the same "
             "fault. Names are replaced; the implementation team holds the key."]
    return {"title": title, "summary": summary, "body": "\n".join(body) + "\n", "source": source, "label": label,
            "checked": checked, "verified": True, "owner": owners(causes),
            "key": [{"ticket": k, "firm": v} for k, v in r.key.items()],
            "rows_before": r.rows_before, "rows_after": r.rows_after, "person": r.person, "doc": r.doc,
            "files": dump(r.bundle)}


