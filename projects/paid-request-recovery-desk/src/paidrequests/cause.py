"""What do the paid requests that got no project have in common that the others do not?"""

import re
from itertools import combinations

from .checks import request_rows
from .tables import Settings, Tables, load

MIN_BROKEN = 3
MIN_PRECISION = 0.8
MIN_RECALL = 0.6
BIG_FILE_MB = 20


def traits(r: dict) -> dict[str, str]:
    """Broad traits come first: at equal fit the broader one is reported."""
    out = {}
    if re.search(r"[-_]", r["target_lang"]):
        out["region"] = "target language has a region or script code"
    if float(r["file_mb"]) > BIG_FILE_MB:
        out["file"] = f"file is over {BIG_FILE_MB} MB"
    out["version"] = f"form version is {r['form_version']}"
    out["form"] = f"form is {r['form']}"
    out["service"] = f"service is {r['service']}"
    out["target"] = f"target language is {r['target_lang']}"
    out["source"] = f"source language is {r['source_lang']}"
    out["client"] = f"client is {r['client']}"
    return out


def shared_cause(tables: Tables, s: Settings) -> dict:
    db = load(tables)
    paid, unpaid = [], []
    for r in request_rows(db):
        if not r["deal_id"]:
            continue
        r["traits"] = list(traits(r).values())
        if r["paid"] and r["paid_at"] <= s.before(s.project_minutes):
            # A project made by hand or by a repair does not show that the sync works.
            r["ok"] = bool(db.execute("SELECT 1 FROM projects WHERE external_ref = ? AND created_by = 'sync'",
                                      (r["deal_id"],)).fetchone())
            paid.append(r)
        elif not r["paid"] and not r["refunds"]:
            unpaid.append(r)
    broken = [r for r in paid if not r["ok"]]
    base = {"found": False, "conditions": [], "broken": len(broken), "paid": len(paid), "others": [], "next": []}
    if len(broken) < MIN_BROKEN:
        return base | {"why": f"Paid requests the sync did not carry over: {len(broken)}. "
                              f"It takes at least {MIN_BROKEN} to look for a shared cause."}
    if len(broken) == len(paid):
        return base | {"why": "Every paid request failed, so no single field stands out. Look at the sync itself first."}

    order: dict[str, int] = {}
    for r in broken:
        for n, t in enumerate(r["traits"]):
            order.setdefault(t, n)
    scored = []
    names = sorted(order, key=order.get)
    for combo in [(t,) for t in names] + list(combinations(names, 2)):
        inside = [r for r in paid if set(combo) <= set(r["traits"])]
        hit = sum(not r["ok"] for r in inside)
        if hit < MIN_BROKEN:
            continue
        precision, recall = hit / len(inside), hit / len(broken)
        scored.append({"conditions": list(combo), "broken_inside": hit, "inside": len(inside),
                       "broken_outside": len(broken) - hit, "outside": len(paid) - len(inside),
                       "precision": precision, "recall": recall, "fit": 2 * precision * recall / (precision + recall)})
    scored.sort(key=lambda c: -c["fit"])  # stable, so fewer and broader conditions win a tie
    good = [c for c in scored if c["precision"] >= MIN_PRECISION and c["recall"] >= MIN_RECALL and c["outside"]]
    singles = [c for c in scored if len(c["conditions"]) == 1][:4]
    if not good:
        return base | {"why": "No field, and no pair of fields, separates the failed requests from the good ones. "
                              "Treat them one by one.", "others": singles}
    best = good[0]
    wanted = set(best["conditions"])
    failed = sorted((r for r in broken if wanted <= set(r["traits"])), key=lambda r: r["paid_at"])
    return base | best | {
        "found": True, "first": failed[0]["paid_at"], "last": failed[-1]["paid_at"],
        "others": [c for c in singles if c["conditions"] != best["conditions"]],
        "next": [r["request_id"] for r in unpaid if wanted <= set(r["traits"])],
        "why": "This is a pattern in the records, not proof. It says where to look first.",
    }
