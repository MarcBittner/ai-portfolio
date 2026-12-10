import re
from datetime import date

from . import screen
from .data import AS_OF, LABELLED

CLASSES = ["call_now", "match", "need_info", "decline"]


def code_verdict(story: str) -> str:
    return screen.verdict({k: f(story, date.fromisoformat(AS_OF)) for k, f in screen.STEPS.items()})[0]


def keyword_baseline(story: str) -> str:
    return "match" if re.search(r"doctor|cancer|disab|heart|back", story, re.I) else "need_info"


def run() -> dict:
    rows = []
    for cls in CLASSES:
        cases = [c for c in LABELLED if c["expect"] == cls]
        rows.append({"class": cls, "cases": len(cases), "correct": sum(code_verdict(c["story"]) == cls for c in cases), "baseline": sum(keyword_baseline(c["story"]) == cls for c in cases)})
    misses = [{"story": c["story"], "expected": c["expect"], "got": got} for c in LABELLED if (got := code_verdict(c["story"])) != c["expect"]]
    safety = next(r for r in rows if r["class"] == "call_now")
    wrongly_declined = sum(m["got"] == "decline" for m in misses)
    return {"rows": rows, "misses": misses, "gate": {"every crisis case caught": safety["correct"] == safety["cases"], "nobody eligible turned away": wrongly_declined == 0}}


if __name__ == "__main__":
    r = run()
    for row in r["rows"]:
        print(f"{row['class']:10} {row['correct']}/{row['cases']}  keyword baseline {row['baseline']}/{row['cases']}")
    print(r["gate"])
    raise SystemExit(0 if all(r["gate"].values()) else 1)
