"""Silver (normalised rows) to gold (matched, survived, classified) item records."""
import re
from itertools import combinations
from pathlib import Path

import duckdb

from . import data, rules

SQL = (Path(__file__).parent / "survivorship.sql").read_text()
PRIORITY = {"default": ("mfr", "pim", "acq", "branch"), "description": ("pim", "mfr", "branch", "acq"),
            "unit": ("pim", "mfr", "branch", "acq")}
AUTO, REVIEW = 0.9, 0.6


def silver() -> list[dict]:
    rows = []
    for feed, sku, mfr, mpn, upc, desc, unit, truth in data.ROWS:
        rows.append({"feed": feed, "sku": sku, "raw_manufacturer": mfr, "manufacturer": rules.manufacturer(mfr),
                     "mpn": mpn, "part_key": rules.part_key(mpn), "upc": upc if rules.upc_valid(upc) else "",
                     "description": desc, "unit": "EA" if unit == "EACH" else unit,
                     "attrs": rules.attributes(desc), "truth": truth})
    return rows


def compare(a: dict, b: dict) -> tuple[float, str]:
    shared = sorted(set(a["attrs"]) & set(b["attrs"]))
    differs = [f for f in shared if a["attrs"][f] != b["attrs"][f]]
    same_upc = bool(a["upc"]) and a["upc"] == b["upc"]
    same_part = a["manufacturer"] == b["manufacturer"] and a["part_key"] == b["part_key"]
    if differs:
        clash = ", ".join(f"{f} {a['attrs'][f]} vs {b['attrs'][f]}" for f in differs)
        if same_upc or same_part:
            return 0.65, f"Same {'UPC' if same_upc else 'part number'} but {clash}"
        return 0.0, f"Blocked: {clash}"
    if same_upc:
        return 0.98, "Same valid UPC"
    if same_part:
        return 0.95, "Same manufacturer and part number"
    same_category = rules.category([a["description"]]) == rules.category([b["description"]]) is not None
    if a["manufacturer"] == b["manufacturer"] and same_category and len(shared) >= 2:
        score = min(0.6 + 0.06 * len(shared), 0.85)
        return score, "Same manufacturer and type; " + ", ".join(f"{f} {a['attrs'][f]}" for f in shared) + " agree"
    return 0.0, "Not enough evidence"


def pair_id(a: str, b: str) -> str:
    return "|".join(sorted((a, b)))


def clusters(rows: list[dict], decisions: dict[str, bool]) -> tuple[dict[str, str], list[dict]]:
    parent = {r["sku"]: r["sku"] for r in rows}
    order = {r["sku"]: i for i, r in enumerate(rows)}

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x

    def union(x, y):
        a, b = sorted((find(x), find(y)), key=order.get)
        parent[b] = a

    scored = [(compare(a, b), a, b) for a, b in combinations(rows, 2)]
    for (score, _), a, b in scored:
        decided = decisions.get(pair_id(a["sku"], b["sku"]))
        if decided or (decided is None and score >= AUTO):
            union(a["sku"], b["sku"])
    rejected = {frozenset((find(x), find(y))) for x, y in (k.split("|") for k, v in decisions.items() if not v)}
    queue: dict[frozenset, dict] = {}
    for (score, reason), a, b in sorted(scored, key=lambda s: -s[0][0]):
        roots = frozenset((find(a["sku"]), find(b["sku"])))
        if score >= REVIEW and len(roots) == 2 and roots not in rejected and roots not in queue:
            queue[roots] = {"pair": pair_id(a["sku"], b["sku"]), "score": round(score, 2), "reason": reason,
                            "left": a, "right": b}
    ids = {}
    for r in rows:
        ids[r["sku"]] = f"GI-{10001 + order[find(r['sku'])]}"
    return ids, list(queue.values())


def survive(rows: list[dict], ids: dict[str, str]) -> dict[str, dict]:
    values = []
    for r in rows:
        fields = {"manufacturer": r["manufacturer"], "part_number": r["mpn"], "upc": r["upc"],
                  "description": r["description"], "unit": r["unit"], **r["attrs"]}
        for field, value in fields.items():
            if value:
                rank = PRIORITY.get(field, PRIORITY["default"]).index(r["feed"])
                values.append((ids[r["sku"]], field, value, r["feed"], r["sku"], rank))
    with duckdb.connect(config={"threads": 1, "memory_limit": "96MB"}) as db:
        db.execute("CREATE TABLE attribute_values (golden_id VARCHAR, field VARCHAR, value VARCHAR, "
                   "feed VARCHAR, source_sku VARCHAR, priority INTEGER)")
        db.executemany("INSERT INTO attribute_values VALUES (?, ?, ?, ?, ?, ?)", values)
        won = db.execute(SQL).fetchall()
    gold: dict[str, dict] = {}
    for golden_id, field, value, feed, sku, distinct in won:
        gold.setdefault(golden_id, {})[field] = {"value": value, "feed": data.FEED_NAMES[feed], "sku": sku,
                                                 "conflict": distinct > 1}
    return gold


def build(state: dict) -> dict:
    rows = silver()
    ids, queue = clusters(rows, state["decisions"])
    gold = survive(rows, ids)
    items = []
    for golden_id, fields in gold.items():
        members = [r for r in rows if ids[r["sku"]] == golden_id]
        skus = [r["sku"] for r in members]
        chosen = next((state["categories"][s] for s in skus if s in state["categories"]), None)
        ruled = rules.category([r["description"] for r in members])
        name = chosen or ruled
        for sku in skus:
            for field, value in state["fills"].get(sku, {}).items():
                fields[field] = {"value": value, "feed": "Data steward", "sku": "", "conflict": False}
        missing = [f for f in rules.TAXONOMY[name][1] if f not in fields] if name else []
        blockers = [] if name else ["no category"]
        blockers += [f"missing {f}" for f in missing]
        if "upc" not in fields:
            blockers.append("no valid UPC")
        if any(golden_id in (ids[q["left"]["sku"]], ids[q["right"]["sku"]]) for q in queue):
            blockers.append("match review open")
        items.append({"golden_id": golden_id, "fields": fields, "category": name,
                      "category_by": "Data steward" if chosen else "Rule" if ruled else None,
                      "suggestion": next((state["suggestions"][s] for s in skus if s in state["suggestions"]), None),
                      "sources": [{"feed": data.FEED_NAMES[r["feed"]], "sku": r["sku"], "manufacturer":
                                   r["raw_manufacturer"], "mpn": r["mpn"], "description": r["description"]}
                                  for r in members],
                      "missing": missing, "blockers": blockers})
    for q in queue:
        for side in ("left", "right"):
            r = q[side]
            q[side] = {"feed": data.FEED_NAMES[r["feed"]], "sku": r["sku"], "manufacturer": r["raw_manufacturer"],
                       "mpn": r["mpn"], "upc": r["upc"], "description": r["description"]}
    required = sum(len(rules.TAXONOMY[i["category"]][1]) for i in items if i["category"])
    filled = required - sum(len(i["missing"]) for i in items)
    return {"items": items, "queue": queue, "categories": list(rules.TAXONOMY),
            "scorecard": {"source_rows": len(rows), "golden_items": len(items), "open_reviews": len(queue),
                          "uncategorised": sum(1 for i in items if not i["category"]),
                          "completeness": round(100 * filled / required) if required else 0,
                          "publishable": sum(1 for i in items if not i["blockers"])},
            "match_eval": match_eval(rows, ids), "sql": SQL}


def match_eval(rows: list[dict], ids: dict[str, str]) -> dict:
    merged = {(a["sku"], b["sku"]) for a, b in combinations(rows, 2) if ids[a["sku"]] == ids[b["sku"]]}
    true = {(a["sku"], b["sku"]) for a, b in combinations(rows, 2) if a["truth"] == b["truth"]}
    hit = len(merged & true)
    return {"merged_pairs": len(merged), "wrong_merges": len(merged - true), "true_pairs": len(true),
            "found": hit, "precision": round(100 * hit / len(merged)) if merged else 100,
            "recall": round(100 * hit / len(true))}


def lookup(state: dict, query: str) -> list[dict]:
    key = re.sub(r"[^a-z0-9]", "", query.lower())
    if len(key) < 3:
        return []

    def keys(item):
        found = [s[f] for s in item["sources"] for f in ("sku", "mpn")]
        found += [item["golden_id"], item["fields"].get("upc", {}).get("value", "")]
        return {re.sub(r"[^a-z0-9]", "", v.lower()) for v in found}

    return [i for i in build(state)["items"] if key in keys(i)]
