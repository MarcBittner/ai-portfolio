"""Checks each sentence of a draft against the passage it cites. No model judges this."""
import re

from .ingest import Passage
from .search import jurisdiction_of, tokens

CITE = re.compile(r"\{([^{}]+)\}")
WORDS = {w: str(i) for i, w in enumerate(
    ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"], 1)}
WORDS |= {"fourteen": "14", "thirty": "30", "sixty": "60", "ninety": "90"}
NEGATION = re.compile(r"\b(not|no|never|without|cannot)\b", re.IGNORECASE)


def sentences(draft: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"])|(?<=\})\s*(?=[A-Z\"])|\n+", draft.strip())
    out: list[str] = []
    lead = ""
    for part in (p.strip() for p in parts):
        if not part:
            continue
        if not CITE.sub("", part).strip(" .;"):
            if out:
                out[-1] += " " + part
            else:
                lead += part + " "
        else:
            out.append(lead + part)
            lead = ""
    return out or ([lead.strip()] if lead else [])


def figures(text: str) -> set[str]:
    text = re.sub(r"\bs(?:ection|\.)\s*\d+", " ", text.lower().replace(",", ""))
    text = re.sub(r"\b(" + "|".join(WORDS) + r")\b", lambda m: WORDS[m.group(1)], text)
    return set(re.findall(r"\d+", text))


def obligation(text: str) -> str:
    low = text.lower()
    if re.search(r"\bmay\b.*\bonly\b", low):
        return "must"
    if re.search(r"\bmay\b(?! not\b)", low):
        return "may"
    return "must" if re.search(r"\b(must|shall|required)\b", low) else ""


def judge(sentence: str, passages: dict[str, Passage], asked_in: str = "") -> dict:
    ids = [c.strip() for c in CITE.findall(sentence)]
    claim = CITE.sub("", sentence).strip()
    out = {"sentence": claim, "cites": ids, "ok": False, "problem": ""}
    if not ids:
        out["problem"] = "No source cited"
        return out
    unknown = [i for i in ids if i not in passages]
    if unknown:
        out["problem"] = f"Cited source does not exist: {unknown[0]}"
        return out
    cited = [passages[i] for i in ids]
    source = " ".join(p.text for p in cited)
    where = jurisdiction_of(claim) or asked_in
    repealed = [p for p in cited if p.repealed_by]
    wrong = [p for p in cited if where and p.juris != where]
    quotes = [q for q in re.findall(r'"([^"]{12,})"', claim) if q.strip(" .").lower() not in source.lower()]
    extra = sorted(figures(claim) - figures(source + " " + " ".join(p.cite for p in cited)))
    have = set(tokens(source + " " + " ".join(f"{p.title} {p.juris}" for p in cited)))
    want = set(tokens(claim))
    cover = len(want & have) / max(len(want), 1)
    if repealed:
        out["problem"] = f"Source was replaced by {repealed[0].repealed_by}"
    elif wrong:
        out["problem"] = f"Source is from {wrong[0].juris}, the question is about {where}"
    elif quotes:
        out["problem"] = "Quoted words do not appear in the source"
    elif extra:
        out["problem"] = f"Figure not in the source: {', '.join(extra)}"
    elif cover < 0.55:
        out["problem"] = f"Source does not cover this wording ({cover:.0%} of the key words found)"
    else:
        # compare with the source clause that shares the most words
        best = max(re.split(r"(?<=\.)\s+|\s+and\s+(?=(?:must|may)\b)", source), key=lambda s: len(want & set(tokens(s))))
        if bool(NEGATION.search(claim)) != bool(NEGATION.search(best)):
            out["problem"] = "Source and draft disagree on 'not'"
        elif {obligation(claim), obligation(best)} == {"may", "must"}:
            out["problem"] = f"Draft says '{obligation(claim)}', source says '{obligation(best)}'"
        else:
            out["ok"] = True
    return out


def check(draft: str, passages: dict[str, Passage], question: str = "") -> list[dict]:
    asked_in = jurisdiction_of(question)
    return [judge(s, passages, asked_in) for s in sentences(draft)]
