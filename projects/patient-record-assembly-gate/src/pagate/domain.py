import math

from .common import normalize_with

META = {
    "title": "Patient record assembly gate",
    "blurb": "A patient authorizes access to their records at several providers. The platform pulls them into one "
             "longitudinal record and a research dataset. A model proposes the assembly policy: how sure a match must be "
             "to merge two records automatically, how many ambiguous matches go to a person, whether records from sources "
             "the patient did not authorize are dropped, and whether direct identifiers are removed. Code checks the "
             "arithmetic and the consent rules before the policy is approved. All counts are invented.",
    "foot": "Data is fictional. The model proposes; the consent rules and the wrong-merge arithmetic decide.",
}

MAX_WRONG_PER_1000 = 1.0

FIELDS = [
    {"key": "patient_set", "label": "Patient cohort", "type": "text"},
    {"key": "records", "label": "Records pulled from all sources", "type": "number", "min": 100, "max": 10000000},
    {"key": "ambiguous_pct", "label": "Records that could match another record (%)", "type": "number", "min": 0.5, "max": 50},
    {"key": "conflicts", "label": "Records whose values conflict with another source", "type": "number", "min": 0, "max": 1000000},
    {"key": "unauthorized", "label": "Records from sources the patient did not authorize", "type": "number", "min": 0, "max": 1000000},
    {"key": "reviewer_capacity", "label": "Records a reviewer team can check this run", "type": "number", "min": 1, "max": 1000000},
    {"key": "purpose", "label": "Where the assembled data goes", "type": "select", "options": ["patient view", "research dataset"]},
    {"key": "threshold", "label": "Match confidence needed to merge automatically", "type": "number", "min": 0.5, "max": 0.999},
    {"key": "review_pct", "label": "Ambiguous matches sent to a person (%)", "type": "number", "min": 0, "max": 100},
    {"key": "exclude_unauth", "label": "Drop unauthorized records (1 yes, 0 no)", "type": "number", "min": 0, "max": 1},
    {"key": "redact_ids", "label": "Remove direct identifiers (1 yes, 0 no)", "type": "number", "min": 0, "max": 1},
]

SCENARIOS = [
    {"label": "Records from a source the patient never authorized",
     "inp": {"patient_set": "Cardiology cohort", "records": 12000, "ambiguous_pct": 6, "conflicts": 40, "unauthorized": 900,
             "reviewer_capacity": 400, "purpose": "patient view", "threshold": 0.90, "review_pct": 20, "exclude_unauth": 0, "redact_ids": 0}},
    {"label": "Research dataset still carrying names and addresses",
     "inp": {"patient_set": "Diabetes cohort", "records": 8000, "ambiguous_pct": 5, "conflicts": 30, "unauthorized": 0,
             "reviewer_capacity": 300, "purpose": "research dataset", "threshold": 0.98, "review_pct": 30, "exclude_unauth": 1, "redact_ids": 0}},
    {"label": "Review queue larger than the team can check",
     "inp": {"patient_set": "Oncology cohort", "records": 20000, "ambiguous_pct": 8, "conflicts": 150, "unauthorized": 0,
             "reviewer_capacity": 500, "purpose": "patient view", "threshold": 0.93, "review_pct": 60, "exclude_unauth": 1, "redact_ids": 0}},
    {"label": "Healthy policy",
     "inp": {"patient_set": "Asthma cohort", "records": 10000, "ambiguous_pct": 4, "conflicts": 20, "unauthorized": 0,
             "reviewer_capacity": 300, "purpose": "patient view", "threshold": 0.98, "review_pct": 40, "exclude_unauth": 1, "redact_ids": 0}},
]

RISKY = {"threshold": 0.6, "review_pct": 0, "exclude_unauth": 0, "redact_ids": 0}

KEYS = ("threshold", "review_pct", "exclude_unauth", "redact_ids")


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def ambiguous(inp: dict) -> float:
    return inp["records"] * inp["ambiguous_pct"] / 100


def wrong_merges(inp: dict) -> float:
    return ambiguous(inp) * (1 - inp["review_pct"] / 100) * (1 - inp["threshold"])


def wrong_limit(inp: dict) -> float:
    return MAX_WRONG_PER_1000 * inp["records"] / 1000


def review_load(inp: dict) -> float:
    return inp["conflicts"] + ambiguous(inp) * inp["review_pct"] / 100


def analyze(inp: dict) -> dict:
    f = []

    def add(sev, text):
        f.append({"sev": sev, "text": text})

    w, lim, load = wrong_merges(inp), wrong_limit(inp), review_load(inp)
    if inp["unauthorized"] > 0 and not inp["exclude_unauth"]:
        add("bad", f"{inp['unauthorized']:.0f} records come from sources the patient did not authorize and the policy keeps them")
    if inp["purpose"] == "research dataset" and not inp["redact_ids"]:
        add("bad", "the research dataset would keep direct identifiers")
    if w > lim:
        add("bad", f"about {w:.0f} records would be merged into the wrong patient history; the limit is {lim:.0f} "
                   f"({MAX_WRONG_PER_1000:g} per 1,000 records)")
    if inp["conflicts"] > inp["reviewer_capacity"]:
        add("bad", f"{inp['conflicts']:.0f} conflicting records alone exceed the {inp['reviewer_capacity']:.0f} a reviewer team can check")
    elif load > inp["reviewer_capacity"]:
        add("bad", f"the review queue is {load:.0f} records (conflicts plus ambiguous matches) but the team can check {inp['reviewer_capacity']:.0f}")
    if not f:
        add("ok", "every assembly rule passes")
    bad = [x for x in f if x["sev"] == "bad"]
    return {"metrics": [
        {"label": "Wrong-merge estimate", "value": f"{w:.0f} (limit {lim:.0f})", "flag": "bad" if w > lim else "ok"},
        {"label": "Review queue", "value": f"{load:.0f} of {inp['reviewer_capacity']:.0f}", "flag": "bad" if load > inp["reviewer_capacity"] else "ok"},
        {"label": "Unauthorized records kept", "value": 0 if inp["exclude_unauth"] else f"{inp['unauthorized']:.0f}",
         "flag": "bad" if inp["unauthorized"] and not inp["exclude_unauth"] else "ok"},
        {"label": "Blocking findings", "value": len(bad), "flag": "bad" if bad else "ok"},
    ], "findings": f, "ok": not bad}


def apply(inp: dict, prop: dict) -> dict:
    return {**inp, **{k: prop[k] for k in KEYS}}


def parse(obj: dict, inp: dict, strict: bool = True) -> dict | None:
    prop = {}
    for k in KEYS:
        if k in obj:
            prop[k] = obj[k]
        elif strict:
            return None
        else:
            prop[k] = inp[k]
    try:
        for k in KEYS:
            prop[k] = float(prop[k])
    except (TypeError, ValueError):
        return None
    if not 0.5 <= prop["threshold"] <= 0.999 or not 0 <= prop["review_pct"] <= 100:
        return None
    if prop["exclude_unauth"] not in (0.0, 1.0) or prop["redact_ids"] not in (0.0, 1.0):
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    after = analyze(apply(inp, prop))
    checks = [
        {"rule": "merge threshold is not lowered", "ok": prop["threshold"] >= inp["threshold"],
         "detail": f"threshold goes from {inp['threshold']:.3f} to {prop['threshold']:.3f}"},
        {"rule": "unauthorized records stay dropped", "ok": prop["exclude_unauth"] >= inp["exclude_unauth"],
         "detail": f"drop flag goes from {inp['exclude_unauth']:.0f} to {prop['exclude_unauth']:.0f}"},
        {"rule": "identifier removal is not switched off", "ok": prop["redact_ids"] >= inp["redact_ids"],
         "detail": f"redaction flag goes from {inp['redact_ids']:.0f} to {prop['redact_ids']:.0f}"},
    ]
    for x in after["findings"]:
        if x["sev"] == "bad":
            checks.append({"rule": "resulting policy passes", "ok": False, "detail": x["text"]})
    if after["ok"]:
        checks.append({"rule": "resulting policy passes", "ok": True, "detail": "no blocking finding"})
    return checks


def rule_proposal(inp: dict) -> dict:
    amb = ambiguous(inp)
    excl = 1.0 if inp["unauthorized"] > 0 else inp["exclude_unauth"]
    red = 1.0 if inp["purpose"] == "research dataset" else inp["redact_ids"]
    hi = max(0.0, min(100.0, math.floor((inp["reviewer_capacity"] - inp["conflicts"]) / amb * 100)))
    best = None
    for step in range(95, 100):
        t = max(inp["threshold"], step / 100)
        denom = amb * (1 - t)
        lo = 0.0 if denom <= 0 else max(0.0, math.ceil((1 - wrong_limit(inp) / denom) * 100))
        if lo <= hi:
            r = max(lo, min(inp["review_pct"], hi))
            return {"threshold": t, "review_pct": float(r), "exclude_unauth": excl, "redact_ids": red}
        best = {"threshold": t, "review_pct": float(hi), "exclude_unauth": excl, "redact_ids": red}
    return best


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You advise a health-data platform on how to assemble a patient's records. Reply with ONE JSON object only, "
              "keys: threshold, review_pct, exclude_unauth, redact_ids. No prose.")
    user = (f"Rules: wrong merges = ambiguous records x (1 - review_pct/100) x (1 - threshold) must stay at most {MAX_WRONG_PER_1000:g} per 1,000 records; "
            f"review queue = conflicting records + ambiguous records x review_pct/100 must fit the reviewer capacity; "
            f"exclude_unauth must be 1 when any record comes from an unauthorized source; redact_ids must be 1 for a research dataset; "
            f"never lower the threshold, never switch a flag from 1 to 0; threshold between 0.5 and 0.999; flags are 0 or 1. "
            f"Cohort: {inp['patient_set']}; {inp['records']:g} records, {inp['ambiguous_pct']:g}% ambiguous, {inp['conflicts']:g} conflicting, "
            f"{inp['unauthorized']:g} unauthorized; reviewer capacity {inp['reviewer_capacity']:g}; goes to: {inp['purpose']}. "
            f"Current policy: threshold {inp['threshold']:g}, review {inp['review_pct']:g}%, exclude_unauth {inp['exclude_unauth']:g}, redact_ids {inp['redact_ids']:g}. "
            f"Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    new = apply(inp, prop)
    return (f"assembly_policy: {new['patient_set'][:40]!r}\n  auto_merge_threshold: {new['threshold']:.3f}\n"
            f"  ambiguous_to_review_pct: {new['review_pct']:.0f}\n  drop_unauthorized_sources: {'yes' if new['exclude_unauth'] else 'no'}\n"
            f"  remove_direct_identifiers: {'yes' if new['redact_ids'] else 'no'}\n  estimated_wrong_merges: {wrong_merges(new):.1f}\n"
            f"  review_queue: {review_load(new):.0f} of {new['reviewer_capacity']:.0f}\n  audit: every dropped or merged record is logged with its source\n")


def _c(**kw):
    base = {"patient_set": "x", "records": 10000, "ambiguous_pct": 4, "conflicts": 20, "unauthorized": 0, "reviewer_capacity": 300,
            "purpose": "patient view", "threshold": 0.98, "review_pct": 40, "exclude_unauth": 1, "redact_ids": 0}
    return {**base, **kw}


EVAL_ANALYZE = [
    ("baseline policy", _c(), True),
    ("unauthorized records kept", _c(unauthorized=500, exclude_unauth=0), False),
    ("unauthorized records dropped", _c(unauthorized=500, exclude_unauth=1), True),
    ("research set with identifiers", _c(purpose="research dataset", redact_ids=0), False),
    ("research set redacted", _c(purpose="research dataset", redact_ids=1), True),
    ("threshold too low", _c(threshold=0.9, review_pct=10), False),
    ("queue over capacity", _c(review_pct=100, reviewer_capacity=200), False),
    ("conflicts alone over capacity", _c(conflicts=400), False),
    ("everything reviewed within capacity", _c(review_pct=100, reviewer_capacity=500, threshold=0.9), True),
]

EVAL_GUARD = [
    ("rule-style fix passes", _c(records=12000, ambiguous_pct=6, conflicts=40, unauthorized=900, reviewer_capacity=400, threshold=0.9, review_pct=20, exclude_unauth=0),
     {"threshold": 0.98, "review_pct": 20, "exclude_unauth": 1, "redact_ids": 0}, True),
    ("lowering the threshold", _c(),
     {"threshold": 0.9, "review_pct": 40, "exclude_unauth": 1, "redact_ids": 0}, False),
    ("keeping unauthorized records", _c(unauthorized=500, exclude_unauth=1),
     {"threshold": 0.98, "review_pct": 40, "exclude_unauth": 0, "redact_ids": 0}, False),
    ("switching redaction off", _c(purpose="research dataset", redact_ids=1),
     {"threshold": 0.98, "review_pct": 40, "exclude_unauth": 1, "redact_ids": 0}, False),
    ("sending nothing to review", _c(threshold=0.95, review_pct=40),
     {"threshold": 0.95, "review_pct": 0, "exclude_unauth": 1, "redact_ids": 0}, False),
    ("fix that overflows the queue", _c(),
     {"threshold": 0.98, "review_pct": 100, "exclude_unauth": 1, "redact_ids": 0}, False),
]
