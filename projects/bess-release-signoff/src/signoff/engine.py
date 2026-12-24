"""Availability model, traceability check and the two release verdicts."""

from __future__ import annotations

import copy
import math

from signoff.data import PACKAGE as PACKAGE_ITEMS
from signoff.data import SITES

BY_ID = {s["id"]: s for s in SITES}
DATASHEET_FACTOR = 0.5
HIGH_SEVERITY = 8


def site(site_id: str, changes: dict | None = None) -> dict:
    """A copy of a site with the visitor's redundancy and spares changes applied."""
    out = copy.deepcopy(BY_ID[site_id])
    for b in out["blocks"]:
        c = (changes or {}).get(b["id"], {})
        if "installed" in c:
            b["installed"] = max(b["needed"], min(int(c["installed"]), b["needed"] + 3))
        if "spares" in c:
            b["spares"] = max(0, min(int(c["spares"]), 1))
    return out


def unit_availability(b: dict, on_evidence: bool) -> float:
    mtbf = b["mtbf_h"] * (DATASHEET_FACTOR if on_evidence and b["evidence"] == "datasheet" else 1.0)
    down = b["repair_h"] + (0 if b["spares"] else b["lead_h"])
    return mtbf / (mtbf + down)


def k_of_n(a: float, n: int, k: int) -> float:
    return math.fsum(math.comb(n, i) * a**i * (1 - a) ** (n - i) for i in range(k, n + 1))


def model(s: dict) -> dict:
    blocks, claimed, backed = [], 1.0, 1.0
    for b in s["blocks"]:
        plain = k_of_n(unit_availability(b, False), b["installed"], b["needed"])
        evid = k_of_n(unit_availability(b, True), b["installed"], b["needed"])
        claimed *= plain
        backed *= evid
        blocks.append({**b, "availability": round(evid * 100, 4), "hours_down_per_year": round((1 - evid) * 8760, 1)})
    worst = max(blocks, key=lambda b: b["hours_down_per_year"])
    return {"blocks": blocks, "datasheet_pct": round(claimed * 100, 3), "backed_pct": round(backed * 100, 3),
            "guarantee_pct": s["guarantee"], "met": backed * 100 >= s["guarantee"], "worst_block": worst["id"],
            "worst_hours": worst["hours_down_per_year"]}


def status(r: dict) -> str:
    if r["measured"] is None:
        return "not run"
    ok = r["measured"] <= r["limit"] if r["op"] == "<=" else r["measured"] >= r["limit"]
    return "passed" if ok else "failed"


def trace(s: dict) -> list[dict]:
    rows = []
    for need_id, need in s["needs"]:
        linked = [r for r in s["requirements"] if r["need"] == need_id]
        if not linked:
            rows.append({"need_id": need_id, "need": need, "id": "", "text": "", "method": "", "result": "",
                         "status": "no requirement"})
        for r in linked:
            result = "" if r["measured"] is None else f"{r['measured']} {r['unit']}"
            rows.append({"need_id": need_id, "need": need, "id": r["id"], "text": r["text"], "method": r["method"],
                         "result": result, "status": status(r)})
    return rows


def assess(site_id: str, changes: dict | None = None) -> dict:
    s = site(site_id, changes)
    m, rows = model(s), trace(s)
    quote, build = [], []
    missing = [p for p in PACKAGE_ITEMS if p not in s["package"]]
    if missing:
        quote.append({"ref": "PKG", "text": f"Quotation package is missing: {', '.join(missing)}."})
    for row in rows:
        if row["status"] == "no requirement":
            quote.append({"ref": row["need_id"], "text": f"Need {row['need_id']} has no requirement."})
        elif row["status"] == "failed":
            quote.append({"ref": row["id"], "text": f"{row['id']} failed: measured {row['result']} against: {row['text']}"})
        elif row["status"] == "not run":
            build.append({"ref": row["id"], "text": f"{row['id']} has no {row['method']} result yet."})
    if not m["met"]:
        quote.append({"ref": m["worst_block"],
                      "text": f"Availability on held evidence is {m['backed_pct']}%, below the {m['guarantee_pct']}% "
                              f"guarantee. {m['worst_block']} is the largest share."})
    for b in m["blocks"]:
        if b["evidence"] == "datasheet":
            build.append({"ref": b["id"], "text": f"{b['id']} rests on a supplier datasheet: no test or field record."})
    for f in s["fmea"]:
        if f["severity"] >= HIGH_SEVERITY and not f["verified"]:
            build.append({"ref": f["id"], "text": f"{f['id']} (severity {f['severity']}) mitigation is not verified."})
    return {
        "site": {k: s[k] for k in ("id", "title", "blurb", "guarantee")},
        "model": m,
        "trace": rows,
        "fmea": [{**f, "rpn": f["severity"] * f["occurrence"] * f["detection"],
                  "open": f["severity"] >= HIGH_SEVERITY and not f["verified"]} for f in s["fmea"]],
        "releases": {
            "quotation": {"yes": not quote, "reasons": quote},
            "construction": {"yes": not quote and not build, "reasons": quote + build},
        },
    }


