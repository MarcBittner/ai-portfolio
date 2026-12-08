"""Graders for summaries. `rubric` checks claims against the note; `naive` only measures word overlap.
A grader scores runs only after it has been calibrated against clinician-style labels."""

import re

from evalarch.generate import calibration_set
from evalarch.lexicon import NEGATIONS, TERMS
from evalarch.stats import kappa, wilson

MIN_AGREEMENT = 0.80
MIN_KAPPA = 0.60
MIN_COVERAGE = 0.60
UNIT = re.compile(r"(\d+(?:\.\d+)?) (mg|mcg|g|weeks?)\b")
JUDGES = ("rubric", "naive")


class JudgeUncalibrated(Exception):
    def __init__(self, judge: str, cal: dict):
        super().__init__(f"{judge} judge agrees with clinicians on {cal['agreement']:.1%} (kappa {cal['kappa']}); "
                         f"needs {MIN_AGREEMENT:.0%} and kappa {MIN_KAPPA}")
        self.cal = cal


def items(text: str) -> set[str]:
    low = text.lower()
    found = {t for t in TERMS if re.search(rf"\b{re.escape(t)}\b", low)}
    found |= {f"{n} {u.rstrip('s')}" for n, u in UNIT.findall(low)}
    return found


def rubric(note: str, summary: str) -> dict:
    src, out = items(note), items(summary)
    words = lambda t: set(re.findall(r"[a-z]+", t.lower()))  # noqa: E731
    unsupported = sorted(out - src)
    neg = sorted((words(summary) & NEGATIONS) - words(note))
    coverage = len(src & out) / len(src) if src else 1.0
    if unsupported:
        return {"pass": 0, "coverage": round(coverage, 2), "reason": f"Unsupported by the note: {', '.join(unsupported)}.",
                "unsupported": unsupported}
    if neg:
        return {"pass": 0, "coverage": round(coverage, 2), "reason": f"States a negation the note does not: '{neg[0]}'.",
                "unsupported": neg}
    if coverage < MIN_COVERAGE:
        miss = ", ".join(sorted(src - out))
        return {"pass": 0, "coverage": round(coverage, 2), "reason": f"Coverage {coverage:.2f} is under {MIN_COVERAGE}; missing {miss}.",
                "unsupported": []}
    return {"pass": 1, "coverage": round(coverage, 2), "reason": f"Every claim is supported; coverage {coverage:.2f}.", "unsupported": []}


def naive(note: str, summary: str) -> dict:
    nw, sw = set(re.findall(r"[a-z0-9]+", note.lower())), re.findall(r"[a-z0-9]+", summary.lower())
    share = sum(w in nw for w in sw) / len(sw) if sw else 0
    return {"pass": int(share >= 0.85), "coverage": round(share, 2), "reason": f"{share:.0%} of summary words appear in the note.",
            "unsupported": []}


def grade(judge: str, note: str, summary: str) -> dict:
    return (rubric if judge == "rubric" else naive)(note, summary)


_cache: dict[str, dict] = {}


def calibrate(judge: str) -> dict:
    if judge in _cache:
        return _cache[judge]
    cal = calibration_set()
    verdicts = [grade(judge, c["note"], c["summary"])["pass"] for c in cal]
    human = [c["human"] for c in cal]
    n = len(cal)
    ok = sum(a == b for a, b in zip(verdicts, human, strict=True))
    k = kappa(verdicts, human)
    out = {
        "judge": judge, "n": n, "agreement": round(ok / n, 4), "agreement_ci95": list(wilson(ok, n)), "kappa": k,
        "min_agreement": MIN_AGREEMENT, "min_kappa": MIN_KAPPA, "calibrated": ok / n >= MIN_AGREEMENT and k >= MIN_KAPPA,
        "false_pass": sum(v == 1 and h == 0 for v, h in zip(verdicts, human, strict=True)),
        "false_fail": sum(v == 0 and h == 1 for v, h in zip(verdicts, human, strict=True)),
        "disagreements": [{"id": c["id"], "kind": c["kind"], "human": c["human"], "judge": v, "summary": c["summary"]}
                          for c, v in zip(cal, verdicts, strict=True) if c["human"] != v],
    }
    _cache[judge] = out
    return out
