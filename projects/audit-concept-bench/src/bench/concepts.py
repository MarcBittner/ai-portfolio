"""Audit concepts: each one is a rule with settings, plan terms that switch it off, and a backtest against chart review."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .data import DRG_872, LAST_TUNING_DAY, NAMES, PRICE, Claims, Line


@dataclass(frozen=True)
class Setting:
    name: str
    label: str
    default: int
    low: int
    high: int
    toggle: bool = False


@dataclass(frozen=True)
class Term:
    payer: str | None
    plan: str
    text: str


@dataclass(frozen=True)
class Concept:
    key: str
    title: str
    vertical: str
    logic: str
    settings: tuple[Setting, ...]
    term: Term | None = None


CONCEPTS = {
    c.key: c
    for c in (
        Concept(
            "unbundled_labs",
            "Lab component billed beside the full panel",
            "Lab coding",
            "Flag 80048 or 82947 paid for the same member, provider and day as 80053.",
            (Setting("skip_59", "Trust modifier 59 (separate service)", 1, 0, 1, True),),
            Term("Southline", "HMO", "Southline HMO contract pays glucose (82947) separately from the panel."),
        ),
        Concept(
            "duplicates",
            "Same service paid twice",
            "Claim edits",
            "Flag a second 93000 or 85025 for the same member, provider and day.",
            (Setting("skip_repeat", "Trust repeat modifiers 76 and 91", 1, 0, 1, True),),
        ),
        Concept(
            "therapy_units",
            "Therapy units above what a session supports",
            "Outpatient therapy",
            "Flag 97110 billed with more units than the limit; recover the units above the limit.",
            (Setting("max_units", "Unit limit per day", 4, 3, 8),),
            Term(None, "Self-funded", "The self-funded plan allows up to 8 units with prior authorization."),
        ),
        Concept(
            "postop_visits",
            "Office visit inside the surgery follow-up period",
            "Professional coding",
            "Flag 99213 by the surgeon's group within N days after 29881.",
            (
                Setting("window", "Days after surgery", 10, 10, 90),
                Setting("skip_24", "Trust modifier 24 (unrelated visit)", 1, 0, 1, True),
            ),
        ),
        Concept(
            "sepsis_drg",
            "Sepsis DRG not supported by the record",
            "Inpatient DRG",
            "Flag DRG 871 with a stay of N days or fewer; recover the difference to DRG 872.",
            (
                Setting("max_los", "Longest stay to flag (days)", 3, 1, 7),
                Setting("skip_organ", "Skip records that document organ dysfunction", 0, 0, 1, True),
            ),
        ),
    )
}


def defaults(concept: Concept) -> dict[str, int]:
    return {s.name: s.default for s in concept.settings} | {"terms": 0}


def exempt(concept: Concept, line: Line) -> bool:
    t = concept.term
    if not t or line.plan != t.plan or (t.payer and line.payer != t.payer):
        return False
    if concept.key == "unbundled_labs":
        return line.code == "82947"
    return line.units <= 8


def run(claims: Claims, concept: Concept, cfg: dict[str, int]) -> dict[str, float]:
    """Flagged line id -> dollars the concept would recover."""
    out: dict[str, float] = {}
    key = concept.key
    days: dict[tuple, list[Line]] = defaultdict(list)
    surgeries: dict[tuple, Line] = {}
    for x in claims.lines:
        days[(x.member, x.provider, x.day)].append(x)
        if x.code == "29881":
            surgeries[(x.member, x.provider)] = x
    for x in claims.lines:
        if cfg["terms"] and exempt(concept, x):
            continue
        same = days[(x.member, x.provider, x.day)]
        if key == "unbundled_labs":
            if x.code in ("80048", "82947") and any(o.code == "80053" for o in same) and not (cfg["skip_59"] and x.mod == "59"):
                out[x.id] = x.paid
        elif key == "duplicates":
            if x.code in ("93000", "85025") and any(o.code == x.code and o.id < x.id for o in same) and not (
                cfg["skip_repeat"] and x.mod in ("76", "91")
            ):
                out[x.id] = x.paid
        elif key == "therapy_units":
            if x.code == "97110" and x.units > cfg["max_units"]:
                out[x.id] = round((x.units - cfg["max_units"]) * PRICE["97110"], 2)
        elif key == "postop_visits":
            s = surgeries.get((x.member, x.provider))
            if x.code == "99213" and s and 0 < (x.day - s.day).days <= cfg["window"] and not (cfg["skip_24"] and x.mod == "24"):
                out[x.id] = x.paid
        elif key == "sepsis_drg":
            stop = cfg["skip_organ"] and x.facts.get("organ")
            if x.code == "DRG 871" and x.facts["los"] <= cfg["max_los"] and not stop:
                out[x.id] = round(x.paid - DRG_872, 2)
    return out


def score(claims: Claims, concept: Concept, hits: dict[str, float], ids: set[str]) -> dict:
    truth = claims.errors[concept.key] & ids
    flagged = set(hits) & ids
    right = flagged & truth
    wrong = flagged - truth
    return {
        "flagged": len(flagged),
        "right": len(right),
        "wrong": len(wrong),
        "missed": len(truth - flagged),
        "precision": round(100 * len(right) / len(flagged)) if flagged else None,
        "found": round(100 * len(right) / len(truth)) if truth else None,
        "dollars_right": round(sum(hits[i] for i in right)),
        "dollars_wrong": round(sum(hits[i] for i in wrong)),
    }


def backtest(claims: Claims, concept: Concept, cfg: dict[str, int], bar: int) -> dict:
    hits = run(claims, concept, cfg)
    tuning = {x.id for x in claims.lines if x.day <= LAST_TUNING_DAY}
    later = {x.id for x in claims.lines} - tuning
    scores = {"tuning": score(claims, concept, hits, tuning), "later": score(claims, concept, hits, later)}
    by_plan = []
    groups: dict[tuple, set[str]] = defaultdict(set)
    for x in claims.lines:
        groups[(x.payer, x.plan)].add(x.id)
    for (payer, plan), ids in sorted(groups.items()):
        by_plan.append({"payer": payer, "plan": plan} | score(claims, concept, hits, ids))
    p = scores["later"]["precision"]
    ready = p is not None and p >= bar
    by_id = {x.id: x for x in claims.lines}
    truth = claims.errors[concept.key]
    queue = sorted(hits, key=lambda i: (-hits[i], i))
    missed = sorted(truth - set(hits))
    return {
        "scores": scores,
        "by_plan": by_plan,
        "ready": ready,
        "bar": bar,
        "queue": [row(by_id[i], hits[i], i in truth) for i in queue],
        "missed": [row(by_id[i], 0, True) for i in missed],
    }


def row(x: Line, dollars: float, error: bool) -> dict:
    return {
        "id": x.id, "member": x.member, "provider": x.provider, "payer": x.payer, "plan": x.plan, "day": x.day.isoformat(),
        "code": x.code, "name": NAMES[x.code], "mod": x.mod, "units": x.units, "paid": x.paid, "dollars": dollars, "error": error,
    }


def evidence(claims: Claims, concept: Concept, line: Line) -> dict:
    """The member's lines with this provider: what a coder opens before agreeing."""
    near = [x for x in claims.lines if x.member == line.member and x.provider == line.provider]
    near.sort(key=lambda x: (x.day, x.id))
    return {
        "line": row(line, 0, line.id in claims.errors[concept.key]),
        "history": [row(x, 0, False) | {"note": x.note, "this": x.id == line.id} for x in near],
        "plan_term": concept.term.text if concept.term and exempt(concept, line) else None,
    }


def spec(claims: Claims, concept: Concept, cfg: dict[str, int], bar: int) -> str:
    result = backtest(claims, concept, cfg, bar)
    out = [f"AUDIT CONCEPT: {concept.title}", f"Vertical: {concept.vertical}", f"Logic: {concept.logic}", "Settings:"]
    for s in concept.settings:
        value = ("yes" if cfg[s.name] else "no") if s.toggle else cfg[s.name]
        out.append(f"  - {s.label}: {value}")
    if concept.term:
        out.append(f"Plan term {'applied' if cfg['terms'] else 'NOT applied'}: {concept.term.text}")
    for name, label in (("tuning", "Jan to Jun (tuning)"), ("later", "Jul to Sep (held out)")):
        s = result["scores"][name]
        precision = "no flags" if s["precision"] is None else f"{s['precision']}% correct"
        out.append(f"{label}: {s['flagged']} flagged, {precision}, {s['missed']} missed, ${s['dollars_right']:,} recoverable")
    out.append(f"Release bar {bar}% on held-out months: {'MET' if result['ready'] else 'NOT MET'}")
    must = [r for r in result["queue"] if r["error"]][:3]
    wrong = [r for r in result["queue"] if not r["error"]][:3]
    out.append("Test cases, must flag: " + (", ".join(r["id"] for r in must) or "none"))
    out.append("Test cases, flagged today but must not be: " + (", ".join(r["id"] for r in wrong) or "none"))
    out.append("Test cases, missed today: " + (", ".join(r["id"] for r in result["missed"][:3]) or "none"))
    out.append("Made-up data; not a clinical or payment decision.")
    return "\n".join(out)


def pairs(claims: Claims) -> list[dict]:
    """Codes billed together on one day: where a new concept can start."""
    days: dict[tuple, list[Line]] = defaultdict(list)
    for x in claims.lines:
        days[(x.member, x.provider, x.day)].append(x)
    seen: dict[tuple, list] = defaultdict(list)
    for group in days.values():
        for i, a in enumerate(group):
            for b in group[i + 1 :]:
                seen[(a.code, b.code)].append(b)
    known = {("80053", "80048"), ("80053", "82947"), ("93000", "93000"), ("85025", "85025")}
    out = [
        {
            "first": a, "second": b, "first_name": NAMES[a], "second_name": NAMES[b], "times": len(v),
            "paid_second": round(sum(x.paid for x in v)), "covered": (a, b) in known, "examples": [x.id for x in v[:3]],
        }
        for (a, b), v in seen.items()
    ]
    return sorted(out, key=lambda r: (r["covered"], -r["paid_second"]))


def outliers(claims: Claims) -> list[dict]:
    """Share of office visits billed at level 5, by provider, against the middle provider."""
    total: dict[str, int] = defaultdict(int)
    top: dict[str, int] = defaultdict(int)
    for x in claims.lines:
        if x.code in ("99213", "99214", "99215") and x.provider.startswith("Clinic"):
            total[x.provider] += 1
            top[x.provider] += x.code == "99215"
    shares = sorted(top[p] / total[p] for p in total)
    middle = (shares[(len(shares) - 1) // 2] + shares[len(shares) // 2]) / 2
    rows = [
        {"provider": p, "visits": total[p], "level5": round(100 * top[p] / total[p]), "peers": round(100 * middle),
         "lead": top[p] / total[p] > 2.5 * middle}
        for p in total
    ]
    return sorted(rows, key=lambda r: -r["level5"])
