"""The release test: every question runs through the same code a user hits."""

from pydantic import BaseModel

from .retrieval import answer

PASS_ANSWERS = 0.9


class CaseResult(BaseModel):
    question: str
    must_refuse: bool
    passed: bool
    got: str
    why: str


class Report(BaseModel):
    answered_right: int
    answerable: int
    refused_right: int
    refusable: int
    passed: bool
    cases: list[CaseResult]


def run(docs: list[dict], cases: list[dict], min_score: float, current_only: bool) -> Report:
    results = []
    for case in cases:
        a = answer(case["question"], docs, min_score, current_only)
        refuse = case["doc"] is None
        if refuse:
            ok = not a.answered
            why = "refused, as it should" if ok else f"answered from '{a.source_title}', which does not cover this"
        elif not a.answered:
            ok, why = False, "refused a question the guidance does cover"
        elif a.source_id != case["doc"] or case["expect"].lower() not in a.text.lower():
            ok, why = False, f"answered from '{a.source_title}', the wrong source"
        else:
            ok, why = True, f"right source: {a.source_title}"
        results.append(CaseResult(question=case["question"], must_refuse=refuse, passed=ok, got=a.text, why=why))
    good = sum(r.passed for r in results if not r.must_refuse)
    total = sum(not r.must_refuse for r in results)
    held = sum(r.passed for r in results if r.must_refuse)
    refusable = len(results) - total
    return Report(answered_right=good, answerable=total, refused_right=held, refusable=refusable,
                  passed=total > 0 and good / total >= PASS_ANSWERS and held == refusable, cases=results)
