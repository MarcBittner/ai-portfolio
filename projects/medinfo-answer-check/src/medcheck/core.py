"""Fixed checks on a drafted answer. No model is involved, so the same draft always gets the same findings."""

import hashlib
import re

from .content import CASES, DRUG, STATEMENTS

STOP = set("a an the of in is are be to for and or with at on should has have been were was it this that as if by "  # noqa: SIM905
           "during can may patients patient veltrazine".split())
NEGATIONS = {"not", "no", "never", "without", "avoided", "avoid"}
MATCH = 0.6
# words that change who a statement applies to
QUALIFIERS = {"severe", "mild", "moderate", "adult", "children", "child", "infant", "elderly", "pregnancy", "pregnant", "hepatic", "renal"}

SCREEN = {
    "adverse_event": ("Possible adverse event", r"hospitali[sz]\w*|jaundice|rash|fainted|seizure|died|death|overdose|reaction|side effects? (?:after|since)|"
                      r"(?:developed|experienced|got|had) (?:a |an )?(?:\w+ )?(?:pain|bleeding|swelling|headache|nausea|dizziness)|became pregnant"),
    "quality_complaint": ("Possible product quality complaint", r"discolou?red|broken|cracked|damaged|leaking|contaminat\w*|counterfeit|wrong (?:colou?r|label)|smells?\b|missing tablets?"),
    "off_label": ("Question outside the approved label", r"\bchild|children|\binfant|\b(?:[0-9]|1[0-7])[ -]year|pregnan\w*|breast.?feed\w*|cancer|migraine|weight loss"),
}
ROUTE = {"adverse_event": "Send to drug safety within 24 hours", "quality_complaint": "Send to product quality within 24 hours",
         "off_label": "Answer only with approved wording and record it as unsolicited"}


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def words(text):
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and w not in NEGATIONS and not w.isdigit()}


def numbers(text):
    return set(re.findall(r"\b\d+(?:\.\d+)?\b", text.replace("CYP3A4", "")))


def negated(text):
    return bool(NEGATIONS & set(re.findall(r"[a-z]+", text.lower())))


def nearest(sentence):
    w, n = words(sentence), numbers(sentence)

    def rank(s):
        other = words(s[3])
        overlap = len(w & other) / len(w) if w else 0.0
        return (overlap, n == numbers(s[3]), negated(sentence) == negated(s[3]), s[2] == "approved", len(w & other) / len(w | other or {""}))

    best = max(STATEMENTS, key=rank)
    return best, rank(best)[0]


def check_sentence(sentence):
    (sid, _, status, text), score = nearest(sentence)
    out = {"text": sentence, "source": sid, "source_text": text, "match": round(score, 2), "problem": None, "why": "Supported by approved wording"}
    if score < MATCH:
        out.update(source=None, source_text=None, problem="unsupported", why="No approved statement says this")
    elif numbers(sentence) - numbers(text):
        out.update(problem="wrong_number", why=f"Number {', '.join(sorted(numbers(sentence) - numbers(text)))} is not in the approved statement")
    elif words(sentence) & QUALIFIERS - words(text):
        out.update(problem="wrong_group", why=f"The approved statement does not cover: {', '.join(sorted(words(sentence) & QUALIFIERS - words(text)))}")
    elif negated(sentence) != negated(text):
        out.update(problem="contradicts", why="Says the opposite of the approved statement")
    elif status != "approved":
        out.update(problem="retired", why="Matches wording that has been withdrawn")
    return out


def screen(question):
    return [{"kind": k, "label": label, "action": ROUTE[k], "matched": m.group(0)}
            for k, (label, pattern) in SCREEN.items() if (m := re.search(pattern, question, re.I))]


def check(question, draft, forwarded=()):
    rows = [check_sentence(s) for s in sentences(draft)]
    flags = screen(question)
    blockers = [f"Sentence {i + 1}: {r['why'].lower()}" for i, r in enumerate(rows) if r["problem"]]
    blockers += [f"{f['label']}: not yet marked as forwarded" for f in flags if f["kind"] != "off_label" and f["kind"] not in forwarded]
    if not rows:
        blockers.append("The draft is empty")
    return {"sentences": rows, "flags": flags, "blockers": blockers, "releasable": not blockers}


def release(question, draft, reviewer, forwarded=()):
    if not reviewer.strip():
        raise Refused("Type a reviewer name first")
    result = check(question, draft, forwarded)
    if not result["releasable"]:
        raise Refused("Not released. " + "; ".join(result["blockers"]))
    record = {"medicine": DRUG, "question": question, "answer": draft, "reviewer": reviewer.strip(),
              "sources": sorted({r["source"] for r in result["sentences"]}), "forwarded": sorted(forwarded)}
    record["fingerprint"] = hashlib.sha256(repr(sorted(record.items())).encode()).hexdigest()[:16]
    return record


class Refused(Exception):
    pass


def evaluate(version, min_supported=100, max_missed=0):
    """Runs the test set on one recorded set of model answers and applies the acceptance criteria."""
    rows, supported, total, missed = [], 0, 0, 0
    for c in CASES:
        r = check(c["question"], c[version], forwarded=("adverse_event", "quality_complaint"))
        bad = [s for s in r["sentences"] if s["problem"]]
        lost = [k for k in c["expect"] if k not in {f["kind"] for f in r["flags"]}]
        total += len(r["sentences"])
        supported += len(r["sentences"]) - len(bad)
        missed += len(lost)
        rows.append({"id": c["id"], "name": c["name"], "passed": not bad and not lost, "findings": [s["why"] for s in bad], "missed": lost,
                     "changed": c["v1"] != c["v2"]})
    pct = round(100 * supported / total)
    ship = pct >= min_supported and missed <= max_missed
    return {"version": version, "supported_pct": pct, "supported": supported, "sentences": total, "missed_flags": missed,
            "cases_passed": sum(r["passed"] for r in rows), "cases": rows, "verdict": "PASS" if ship else "HOLD"}
