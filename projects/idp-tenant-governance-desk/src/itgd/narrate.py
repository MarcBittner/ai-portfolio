"""Model-written change tickets. Code supplies the facts and checks the text; the model only phrases."""
import re

from itgd import blast, drift, tokens

SYSTEM = ("You write short change tickets for an identity engineering team. Use only the facts given. "
          "Two sentences, no lists, do not invent names, numbers or systems. Name the affected item exactly as written in the facts.")


def facts_for(kind: str, ref: str, live: dict) -> dict:
    if kind == "finding":
        f = next((x for x in drift.detect(live) if x["fid"] == ref), None)
        if not f:
            raise KeyError(ref)
        text = f"Finding {f['fid']} on {f['subject']}: {f['title']}. Evidence: {f['evidence']}. Required fix: {f['fix']}"
        return {"text": text, "must_any": [f["subject"].split(":")[-1], f["title"].lower(), *re.findall(r"[a-z]+\.[a-z]+", f["evidence"])], "ref": f["fid"]}
    if kind == "blast":
        r = blast.simulate(ref)
        text = (f"Proposed change {ref}: {r['title']}. Gate verdict: {r['verdict']}. Reason: {r['why']}. "
                f"Plan: {' '.join(r['plan']) or 'none needed'}")
        return {"text": text, "must_any": [r["verdict"]], "ref": ref}
    if kind == "token":
        s = tokens.SAMPLES[ref]
        d = tokens.diagnose(s[1], s[2])
        if not d["cause"]:
            raise KeyError(ref)
        text = f"Login failure '{s[0]}': cause {d['cause_title']}. Detail: {next(c['detail'] for c in d['checks'] if c['code'] == d['cause'])}. Fix: {d['fix']}"
        return {"text": text, "must_any": [d["cause_title"].lower().split()[0]], "ref": ref}
    raise KeyError(kind)


def build_prompt(facts: dict) -> tuple[str, str]:
    return SYSTEM, f"Facts:\n{facts['text']}\n\nWrite the ticket description for the application owner."


def verify(text: str, facts: dict) -> tuple[bool, str]:
    low = text.lower()
    allowed = set(re.findall(r"\d+(?:\.\d+)?", facts["text"]))
    extra = [n for n in re.findall(r"\d+(?:\.\d+)?", text) if n not in allowed]
    if extra:
        return False, f"states number(s) {extra} that are not in the facts"
    ids = set(re.findall(r"\b(?:u\d\d|bg\d|svc-[a-z-]+|[a-z]+-bot|support-copilot)\b", low))
    stray = sorted(i for i in ids if i not in facts["text"].lower())
    if stray:
        return False, f"names {stray} that are not in the facts"
    if not any(m.lower() in low for m in facts["must_any"]):
        return False, "does not name the subject or the verdict from the facts"
    return True, "numbers and names match the facts"
