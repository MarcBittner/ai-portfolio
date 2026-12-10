from chartdesk import charts
from chartdesk.summarize import summarize


def score(version: str, added: list[dict] | None = None) -> dict:
    need = hit = 0
    wrong, missed = [], []
    for pid, label in charts.LABELS.items():
        said = {(c["section"], c["term"]) for c in summarize(pid, version)}
        for item in label["need"]:
            need += 1
            if item in said:
                hit += 1
            else:
                missed.append({"patient": pid, "section": item[0], "term": item[1]})
        never = set(label["never"]) | {(a["section"], a["term"]) for a in added or [] if a["patient"] == pid}
        wrong += [{"patient": pid, "section": s, "term": t} for s, t in sorted(never & said)]
    return {"version": version, "needed": need, "found": hit, "missed": missed, "wrong": wrong,
            "allergy_misses": sum(m["section"] == "allergies" for m in missed)}


def gate(candidate: str, production: str, added: list[dict] | None = None) -> dict:
    new, old = score(candidate, added), score(production, added)
    reasons = []
    if len(new["wrong"]) > len(old["wrong"]):
        reasons.append(f"states {len(new['wrong'])} wrong facts, production states {len(old['wrong'])}")
    if new["found"] < old["found"]:
        reasons.append(f"finds {new['found']} of {new['needed']} required facts, production finds {old['found']}")
    if new["allergy_misses"]:
        reasons.append(f"misses {new['allergy_misses']} allergy")
    return {"candidate": new, "production": old, "ship": not reasons, "reasons": reasons}
