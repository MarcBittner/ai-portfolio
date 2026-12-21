"""Decision ledger: a trade-off is recorded with options, the rejected ones, an owner and a review date."""

from __future__ import annotations

AXES = ["speed", "scalability", "reliability", "cost", "maintainability"]


def validate(d: dict, known_owners: set[str] | None = None) -> list[str]:
    errs = []
    if len((d.get("title") or "").strip()) < 5:
        errs.append("title is required")
    options = d.get("options") or []
    if len(options) < 2:
        errs.append("at least two options are needed")
    chosen = d.get("chosen")
    names = [o.get("name") for o in options]
    if chosen not in names:
        errs.append("the chosen option must be one of the options")
    for o in options:
        if o.get("name") != chosen and len((o.get("rejected_because") or "").strip()) < 8:
            errs.append(f"state why '{o.get('name')}' was rejected")
        scores = o.get("scores") or {}
        if set(scores) != set(AXES) or any(not isinstance(v, int) or not 1 <= v <= 5 for v in scores.values()):
            errs.append(f"'{o.get('name')}' needs a 1 to 5 score on {', '.join(AXES)}")
    if not (d.get("owner") or "").strip():
        errs.append("an owner is required")
    elif known_owners is not None and d["owner"] not in known_owners:
        errs.append("the owner must be an engineer on the team")
    if not (d.get("review_on") or "").strip():
        errs.append("a review date is required")
    return errs


def assess(d: dict) -> dict:
    errs = validate(d)
    if errs:
        return {"accepted": False, "errors": errs}
    weights = d.get("weights") or {a: 1 for a in AXES}
    total_w = sum(weights.get(a, 1) for a in AXES)
    ranked = []
    for o in d["options"]:
        s = sum(o["scores"][a] * weights.get(a, 1) for a in AXES) / total_w
        ranked.append({"name": o["name"], "weighted": round(s, 2), "scores": o["scores"]})
    ranked.sort(key=lambda r: -r["weighted"])
    chosen = next(r for r in ranked if r["name"] == d["chosen"])
    note = ""
    if ranked[0]["name"] != d["chosen"]:
        note = (
            f"'{ranked[0]['name']}' scores higher ({ranked[0]['weighted']} against {chosen['weighted']}) "
            "on these weights; the record must say what the scores do not capture."
        )
    weakest = min(AXES, key=lambda a: chosen["scores"][a])
    return {
        "accepted": True,
        "ranked": ranked,
        "chosen": d["chosen"],
        "weakest_axis": weakest,
        "mitigation_required": chosen["scores"][weakest] <= 2,
        "note": note,
    }


TEAM = {"Mina", "Tomas", "Ife", "Raúl"}
SAMPLE = {
    "title": "Shard the ledger by account id",
    "owner": "Mina",
    "review_on": "2027-03-01",
    "chosen": "Shard by account id",
    "options": [
        {
            "name": "Single primary, bigger instance",
            "rejected_because": "Writes cap out near 2x today's peak and the move later needs downtime.",
            "scores": {"speed": 5, "scalability": 2, "reliability": 3, "cost": 3, "maintainability": 4},
        },
        {
            "name": "Shard by account id",
            "scores": {"speed": 3, "scalability": 5, "reliability": 4, "cost": 3, "maintainability": 3},
        },
        {
            "name": "Event-sourced ledger on a log",
            "rejected_because": "Best long-term fit but the team has not run one in production yet.",
            "scores": {"speed": 2, "scalability": 5, "reliability": 4, "cost": 2, "maintainability": 2},
        },
    ],
}
