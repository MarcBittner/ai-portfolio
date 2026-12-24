import re

from .chunking import sentences
from .index import STOP

CITE = re.compile(r"\[([A-Z]{2,4}-\d{3})\]")
FIGURE = re.compile(r"\d[\d,.]*\d|\d")


def words(text: str) -> set[str]:
    return {w[:6] for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP and len(w) > 2}


def check(draft: str, documents: dict[str, dict]) -> dict:
    """`documents` holds only what the role may read; anything else is reported as not available."""
    results = []
    # "Sentence. [ID]" keeps the citation with its sentence.
    draft = re.sub(r"([.?!])\s*((?:\[[A-Z]{2,4}-\d{3}\]\s*)+)", r" \2\1 ", draft)
    for sentence in sentences(draft):
        cited = CITE.findall(sentence)
        claim = re.sub(r"\s+([.?!])", r"\1", CITE.sub("", sentence)).strip()
        problems = []
        if not cited:
            problems.append("no citation")
        missing = [c for c in cited if c not in documents]
        problems += [f"{c} is not available to this role" for c in missing]
        sources = [documents[c] for c in cited if c in documents]
        problems += [
            f"{d['doc_id']} was superseded by {d['superseded_by']}" for d in sources if d["superseded_by"]
        ]
        if sources:
            text = " ".join(f"{d['title']} {d['body']} {d['dated']} {d['custodian']}" for d in sources)
            figures = {f.rstrip(".,") for f in FIGURE.findall(claim)}
            unseen = sorted(figures - {f.rstrip(".,") for f in FIGURE.findall(text)})
            if unseen:
                problems.append("figure not in the cited source: " + ", ".join(unseen))
            said = words(claim)
            if said and len(said & words(text)) / len(said) < 0.5:
                problems.append("most of the wording is not in the cited source")
        results.append({"sentence": claim, "cited": cited, "problems": problems})
    bad = sum(bool(r["problems"]) for r in results)
    return {
        "sentences": results,
        "unsupported": bad,
        "unsupported_rate": round(bad / len(results), 3) if results else 0.0,
    }
