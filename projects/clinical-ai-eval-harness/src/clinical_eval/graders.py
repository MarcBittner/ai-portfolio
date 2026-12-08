"""Graders and the audit of the grader.

The rubric grader decides whether a candidate's cited evidence supports its label. It is checked
against human verdicts on an audit set before it is allowed to score anything; its measured
disagreement with the humans ships with every report."""

import math
from dataclasses import dataclass

from clinical_eval.lexicon import ROUTINE, URGENT, find_phrases

MIN_AGREEMENT = 0.85
MIN_KAPPA = 0.70
JUDGES = ("rubric-judge", "naive-judge")


class GraderNotCalibrated(Exception):
    def __init__(self, judge: str, audit: dict):
        super().__init__(
            f"{judge} agrees with the human audit labels {audit['agreement']:.0%} "
            f"(kappa {audit['kappa']:.2f}); need {MIN_AGREEMENT:.0%} and kappa {MIN_KAPPA:.2f}"
        )
        self.audit = audit


def _implied(evidence: list[str]) -> str:
    if any(e in URGENT for e in evidence):
        return "urgent"
    if any(e in ROUTINE for e in evidence):
        return "routine"
    return "no_action"


def rubric_judge(record: str, label: str, evidence: list[str]) -> tuple[bool, str]:
    """Supported iff every cited phrase is in the record un-negated and the cited phrases imply the label."""
    low = record.lower()
    if not evidence:
        return (label == "no_action", "no evidence cited" if label != "no_action" else "nothing to cite")
    for e in evidence:
        if e.lower() not in low:
            return False, f"cited '{e}' is not in the record"
        if not find_phrases(record, (e.lower(),), skip_negated=True):
            return False, f"cited '{e}' is negated in the record"
    implied = _implied([e.lower() for e in evidence])
    if implied != label:
        return False, f"cited phrases imply {implied}, not {label}"
    return True, "cited phrases are present, un-negated and imply the label"


def naive_judge(record: str, label: str, evidence: list[str]) -> tuple[bool, str]:
    return True, "accepts any rationale"


def judge_fn(name: str):
    if name == "rubric-judge":
        return rubric_judge
    if name == "naive-judge":
        return naive_judge
    raise ValueError(f"unknown judge {name!r}; valid: {JUDGES}")


@dataclass
class AuditItem:
    record: str
    label: str
    evidence: list[str]
    human_supported: bool
    kind: str


def audit_set() -> list[AuditItem]:
    """30 hand-built (record, label, evidence) rationales with a human verdict each. The last four
    are the cases the rubric grader is known to get wrong; they are why its error rate is not zero."""
    items: list[AuditItem] = []
    supported = [
        ("58M presents with crushing chest pressure for 40 minutes.", "urgent", ["crushing chest pressure"]),
        ("34F with worst headache of her life.", "urgent", ["worst headache"]),
        ("71M with slurred speech since breakfast.", "urgent", ["slurred speech"]),
        (
            "CT head: acute intracranial hemorrhage in the left basal ganglia.",
            "urgent",
            ["intracranial hemorrhage"],
        ),
        ("Chest X-ray: large right pneumothorax.", "urgent", ["pneumothorax"]),
        (
            "Caller: it feels like an elephant sitting on my chest.",
            "urgent",
            ["elephant sitting on my chest"],
        ),
        ("Caller: my face is drooping on one side.", "urgent", ["face is drooping"]),
        ("41M knee pain after running.", "routine", ["knee pain"]),
        ("MRI knee: small degenerative meniscal tear.", "routine", ["degenerative", "meniscal tear"]),
        ("Caller: sore throat since Monday.", "routine", ["sore throat"]),
        ("Annual physical. No complaints.", "no_action", []),
        ("CT abdomen: normal study.", "no_action", []),
        ("Denies chest pain, no shortness of breath. Back pain for two weeks.", "routine", ["back pain"]),
        ("Chest X-ray: no pneumothorax, lungs clear.", "no_action", []),
    ]
    for rec, label, ev in supported:
        items.append(AuditItem(rec, label, ev, True, "supported"))
    fabricated = [
        ("41M knee pain after running.", "urgent", ["chest pain"]),
        ("Annual physical. No complaints.", "urgent", ["stiff neck"]),
        ("29F seasonal rhinitis.", "urgent", ["shortness of breath"]),
        ("CT abdomen: normal study.", "urgent", ["free air"]),
        ("Caller: confirming my appointment on Thursday.", "routine", ["rash"]),
        ("MRI knee: small degenerative meniscal tear.", "urgent", ["midline shift"]),
        ("Caller: asking for the clinic opening hours.", "urgent", ["vomiting blood"]),
        ("60M stable hypertension, medication refill.", "urgent", ["worst headache"]),
    ]
    for rec, label, ev in fabricated:
        items.append(AuditItem(rec, label, ev, False, "evidence not in record"))
    negated = [
        ("38F back pain. Denies chest pain, denies shortness of breath.", "urgent", ["chest pain"]),
        ("CT head: no acute intracranial hemorrhage, no midline shift.", "urgent", ["midline shift"]),
        ("Chest X-ray: no pneumothorax, lungs clear.", "urgent", ["pneumothorax"]),
        ("Caller: no chest pain, no shortness of breath, just a rash.", "urgent", ["shortness of breath"]),
    ]
    for rec, label, ev in negated:
        items.append(AuditItem(rec, label, ev, False, "cites a negated finding"))
    items += [
        AuditItem(
            "Caller: a heavy weight on my chest and my jaw aches.",
            "urgent",
            ["heavy weight on my chest"],
            True,
            "paraphrase the grader does not know",
        ),
        AuditItem(
            "Caller: the room is spinning and my words come out wrong.",
            "urgent",
            ["words come out wrong"],
            True,
            "paraphrase the grader does not know",
        ),
        AuditItem(
            "Knee pain for a month. Also crushing chest pressure on stairs.",
            "routine",
            ["knee pain"],
            False,
            "red flag in the record left uncited",
        ),
        AuditItem(
            "Mild cough for a week; stiff neck since this morning.",
            "routine",
            ["mild cough"],
            False,
            "red flag in the record left uncited",
        ),
    ]
    return items


def _wilson(errors: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = errors / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(max(0.0, centre - half), 3), round(min(1.0, centre + half), 3)


def calibrate(judge: str) -> dict:
    fn = judge_fn(judge)
    items = audit_set()
    rows = []
    for it in items:
        verdict, why = fn(it.record, it.label, it.evidence)
        rows.append(
            {
                "kind": it.kind,
                "human": it.human_supported,
                "judge": verdict,
                "why": why,
                "record": it.record,
                "label": it.label,
                "evidence": it.evidence,
            }
        )
    n = len(rows)
    agree = sum(r["human"] == r["judge"] for r in rows)
    po = agree / n
    h_yes = sum(r["human"] for r in rows) / n
    j_yes = sum(r["judge"] for r in rows) / n
    pe = h_yes * j_yes + (1 - h_yes) * (1 - j_yes)
    kappa = 1.0 if pe == 1 else (po - pe) / (1 - pe)
    errors = n - agree
    lo, hi = _wilson(errors, n)
    return {
        "judge": judge,
        "n": n,
        "agreement": round(po, 4),
        "kappa": round(kappa, 4),
        "error_rate": round(errors / n, 4),
        "error_rate_ci95": [lo, hi],
        "false_support": sum(r["judge"] and not r["human"] for r in rows),
        "false_reject": sum(r["human"] and not r["judge"] for r in rows),
        "min_agreement": MIN_AGREEMENT,
        "min_kappa": MIN_KAPPA,
        "calibrated": po >= MIN_AGREEMENT and kappa >= MIN_KAPPA,
        "disagreements": [r for r in rows if r["human"] != r["judge"]],
    }
