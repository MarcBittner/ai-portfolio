"""SOC 2 evidence pack: every control with its status, the findings that fail it, and the evidence behind each
statement, re-read from the sources when the pack is built."""

from supplychain import estate
from supplychain.controls import CONTROLS, NOT_ASSESSED


def build(result: dict) -> dict:
    rows = []
    for cid, (stmt, question) in CONTROLS.items():
        fs = [f for f in result["findings"] if f["control"] == cid]
        sup = result["support"].get(cid, [])
        if fs:
            status, items = "failing", [(f["id"], e) for f in fs for e in f["evidence"]]
        elif sup:
            status, items = "passing", [("supporting record", e) for e in sup]
        else:
            status, items = "not assessed", []
        rows.append({"id": cid, "statement": stmt, "customer_question": question, "status": status,
                     "findings": [f["id"] for f in fs], "note": NOT_ASSESSED.get(cid, ""),
                     "evidence": [{"for": who, "locator": e["locator"], "excerpt": e["excerpt"],
                                   "reread_matches": estate.resolve(e) == e["excerpt"]} for who, e in items]})
    counts = {s: sum(r["status"] == s for r in rows) for s in ("passing", "failing", "not assessed")}
    return {"run": result["id"], "period": "sample window, synthetic data", "controls": rows, "counts": counts,
            "evidence_items": sum(len(r["evidence"]) for r in rows),
            "all_reread_match": all(e["reread_matches"] for r in rows for e in r["evidence"])}


def markdown(pack: dict) -> str:
    out = [f"# SOC 2 evidence pack (run {pack['run']})", "",
           f"{pack['counts']['passing']} passing, {pack['counts']['failing']} failing, "
           f"{pack['counts']['not assessed']} not assessed. {pack['evidence_items']} evidence items, "
           f"each re-read from its source ({'all match' if pack['all_reread_match'] else 'MISMATCH'}).", ""]
    for r in pack["controls"]:
        out += [f"## {r['id']} - {r['statement']}", f"Status: **{r['status']}**"]
        if r["findings"]:
            out.append("Findings: " + ", ".join(r["findings"]))
        if r["note"]:
            out.append(f"Not assessed: {r['note']}")
        out += [f"- `{e['locator']}` ({e['for']}): `{e['excerpt']}`" for e in r["evidence"]] + [""]
    return "\n".join(out)
