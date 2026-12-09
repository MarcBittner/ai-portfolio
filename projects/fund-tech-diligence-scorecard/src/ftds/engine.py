"""Scoring and the plan. Everything here is deterministic; the model only proposes readings of lines."""
from ftds.controls import CONTROLS, DOMAINS, INJECTION, read_line
from ftds.data import PACKS, lines


def findings(pack_id: str, accepted: dict[str, str] | None = None) -> list[dict]:
    """Rule findings plus reviewer-accepted model proposals ({"LINE|CONTROL": "gap"|"met"})."""
    out = []
    for ln in lines(pack_id):
        for cid, status in read_line(ln["text"]):
            out.append({"control": cid, "status": status, "line": ln["id"], "quote": ln["text"], "by": "rule"})
    by_id = {ln["id"]: ln for ln in lines(pack_id)}
    for key, status in (accepted or {}).items():
        lid, _, cid = key.partition("|")
        ln = by_id.get(lid)
        if ln is None or cid not in CONTROLS or status not in ("gap", "met") or INJECTION.search(ln["text"]):
            raise ValueError(f"not a proposal that can be accepted: {key}")
        out.append({"control": cid, "status": status, "line": lid, "quote": ln["text"], "by": "model, accepted"})
    return out


def quarantined(pack_id: str) -> list[dict]:
    return [{"line": ln["id"], "quote": ln["text"]} for ln in lines(pack_id) if INJECTION.search(ln["text"])]


def scorecard(pack_id: str, accepted: dict[str, str] | None = None) -> dict:
    found = findings(pack_id, accepted)
    controls = []
    for cid, c in CONTROLS.items():
        ev = [f for f in found if f["control"] == cid]
        # a single gap outweighs any number of reassurances
        status = "gap" if any(f["status"] == "gap" for f in ev) else "met" if ev else "no evidence"
        controls.append({"id": cid, "domain": c["domain"], "title": c["title"], "weight": c["weight"], "status": status, "evidence": ev})
    domains = []
    for d in DOMAINS:
        cs = [c for c in controls if c["domain"] == d]
        gaps = [c for c in cs if c["status"] == "gap"]
        if any(c["weight"] >= 3 for c in gaps):
            rating = "red"
        elif gaps:
            rating = "amber"
        elif all(c["status"] == "met" for c in cs):
            rating = "green"
        else:
            rating = "not assessed"
        domains.append({"domain": d, "rating": rating, "controls": cs})
    total = sum(c["weight"] for c in controls)
    score = round(100 * sum(c["weight"] for c in controls if c["status"] == "met") / total)
    covered = sum(1 for c in controls if c["status"] != "no evidence")
    return {"pack": pack_id, "name": PACKS[pack_id]["name"], "score": score, "covered": covered, "of": len(controls),
            "gaps": sum(1 for c in controls if c["status"] == "gap"), "domains": domains,
            "quarantined": quarantined(pack_id), "plan": plan(controls)}


def plan(controls: list[dict]) -> dict:
    items = []
    for c in controls:
        spec = CONTROLS[c["id"]]
        if c["status"] == "gap":
            items.append({"control": c["id"], "by_day": spec["by_day"], "action": spec["fix"], "cost_k": spec["cost_k"],
                          "weight": spec["weight"], "because": c["evidence"][0]["line"]})
        elif c["status"] == "no evidence":
            items.append({"control": c["id"], "by_day": 30, "action": f"Obtain evidence that {spec['short']}", "cost_k": 0,
                          "weight": spec["weight"], "because": "no evidence supplied"})
    items.sort(key=lambda i: (i["by_day"], -i["weight"], i["control"]))
    return {"items": items, "cost_k": sum(i["cost_k"] for i in items)}


def plan_text(card: dict, approver: str) -> str:
    rows = [f"# 100-day technology plan: {card['name']}", f"Approved by {approver}. Control score {card['score']}/100, "
            f"evidence for {card['covered']} of {card['of']} controls. Costs are planning assumptions.", ""]
    rows += [f"- Day {i['by_day']}: {i['action']} ({'$' + str(i['cost_k']) + 'k' if i['cost_k'] else 'no spend'}; {i['control']}, {i['because']})"
             for i in card["plan"]["items"]]
    return "\n".join(rows + ["", f"Total estimated spend: ${card['plan']['cost_k']}k"])
