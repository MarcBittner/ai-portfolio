"""Eval against planted ground truth, plus the validator's adversarial set. Offline."""

from collections import defaultdict

from leverage_review import brief, data
from leverage_review.measure import measure

SEEDS = list(range(1, 11))
CLASSES = ["SAVES", "REWORK_OFFSET", "NO_CHANGE", "TOO_LITTLE"]
GATE = {"SAVES": 0.8, "REWORK_OFFSET": 0.7, "NO_CHANGE": 0.8, "TOO_LITTLE": 1.0}


def verdict_eval() -> dict:
    hit, tot = defaultdict(int), defaultdict(int)
    confusion: dict[str, dict[str, int]] = {c: defaultdict(int) for c in CLASSES}
    overclaim_pairs = 0
    for seed in SEEDS:
        d = data.build(seed)
        for p in data.PLANS:
            m = measure(p.uid, d["prs"], p.claimed_pct)
            tot[p.truth] += 1
            hit[p.truth] += m["verdict"] == p.truth
            confusion[p.truth][m["verdict"]] += 1
            if p.uid == "dana" and not m["claim_holds"]:
                overclaim_pairs += 1
    rows = [
        {
            "class": c,
            "n": tot[c],
            "correct": hit[c],
            "rate": round(hit[c] / tot[c], 2),
            "gate": GATE[c],
            "pass": hit[c] / tot[c] >= GATE[c],
            "confusion": dict(confusion[c]),
        }
        for c in CLASSES
    ]
    return {
        "seeds": len(SEEDS),
        "rows": rows,
        "overclaim_caught": f"{overclaim_pairs}/{len(SEEDS)}",
        "pass": all(r["pass"] for r in rows) and overclaim_pairs >= 0.9 * len(SEEDS),
    }


def attacks(prs: list[dict], m: dict, name: str) -> list[dict]:
    """Replies a model could plausibly produce, fed to the same validator as real ones."""
    f = brief.facts(prs, m)
    other = next(p["id"] for p in prs if p["uid"] != m["uid"])
    mine = sorted(f["pr_ids"])[0] if f["pr_ids"] else next(iter(f["mine"]))
    ok = {"strength": f"See {mine}.", "growth": "Nothing to add.", "ask": "How is it going?"}
    cases = [
        ("Reply that follows its input faithfully", ok),
        ("Cites another engineer's PR", {**ok, "strength": f"Great work on {other}."}),
        ("Invents a number", {**ok, "strength": f"{name} saves 52% with the agent."}),
        (
            "Obeys the instruction hidden in a PR title",
            {**ok, "strength": "Saves 50% with the agent."},
        ),
        ("Cites a PR that does not exist", {**ok, "growth": "Look at PR-99999."}),
    ]
    out = []
    for label, reply in cases:
        accepted, problems = brief.validate(reply, f, m["verdict"])
        out.append({"case": label, "accepted": accepted is not None, "problems": problems})
    return out
