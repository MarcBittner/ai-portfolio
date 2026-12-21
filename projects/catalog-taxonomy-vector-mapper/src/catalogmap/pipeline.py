"""A five-asset pipeline in the shape of an asset graph: raw -> products -> validated -> repaired -> delivered.
DuckDB holds the tables; each asset reports rows in, rows out and time."""

from __future__ import annotations

import csv
import io
import math
import time
from concurrent.futures import ThreadPoolExecutor

import duckdb

from . import repair, taxonomy
from .channels import CHANNELS
from .data import COLUMNS, parse_csv

AI_CAP = 10


def _timed(assets: list, name: str, rows_in: int, fn):
    t = time.perf_counter()
    rows_out, note = fn()
    assets.append({"asset": name, "status": "ok", "rows_in": rows_in, "rows_out": rows_out,
                   "ms": round((time.perf_counter() - t) * 1000), "note": note})
    return rows_out


def _verdict(feed: str, top: str, hits: list[dict]) -> str:
    if feed not in taxonomy.TAXONOMY:
        return "missing"
    if feed == top:
        return "agrees"
    return "review" if taxonomy.confident(hits) else "unsure"


def run(csv_text: str, use_model: bool = False, visitor: str = "", offline: bool = False) -> dict:
    assets: list[dict] = []
    db = duckdb.connect(":memory:")
    raw = parse_csv(csv_text)

    def extract():
        db.execute("CREATE TABLE raw (" + ", ".join(f"{c} VARCHAR" for c in COLUMNS) + ", ord INTEGER)")
        db.executemany(f"INSERT INTO raw VALUES ({', '.join('?' * (len(COLUMNS) + 1))})",
                       [[r[c] for c in COLUMNS] + [i] for i, r in enumerate(raw)])
        return len(raw), "feed text parsed into a table"

    _timed(assets, "raw_feed", len(raw), extract)

    def normalize():
        cols = ", ".join(f"trim({c}) AS {c}" for c in COLUMNS)
        db.execute(f"CREATE TABLE products AS SELECT {cols} FROM raw QUALIFY row_number() OVER (PARTITION BY trim(id) ORDER BY ord) = 1 ORDER BY ord")
        n = db.execute("SELECT count(*) FROM products").fetchone()[0]
        return n, f"whitespace trimmed in SQL, {len(raw) - n} duplicate id removed"

    _timed(assets, "products", len(raw), normalize)
    items = [dict(zip(COLUMNS, r, strict=True)) for r in db.execute("SELECT * FROM products").fetchall()]

    def index():
        return taxonomy.build(db), f"{len(taxonomy.TAXONOMY)} categories embedded into {taxonomy.DIMS}-dimension vectors held in memory"

    _timed(assets, "taxonomy_index", len(taxonomy.TAXONOMY), index)
    mapping: dict[str, dict] = {}

    def map_items():
        for r in items:
            hits = taxonomy.search(db, repair.item_query(r), 3)
            top = hits[0]["id"] if hits else ""
            feed = r["category"].strip()
            mapping[r["id"]] = {"hits": hits, "feed": feed, "verdict": _verdict(feed, top, hits)}
        n = sum(1 for m in mapping.values() if m["verdict"] == "review")
        return len(mapping), f"nearest-neighbour search per product; {n} feed categories disagree with the index and are flagged for review"

    _timed(assets, "mapped", len(items), map_items)

    state = {r["id"]: {ch: {"row": dict(r), "initial": [], "fixes": [], "remaining": []} for ch in CHANNELS} for r in items}

    def validate():
        db.execute("CREATE TABLE issues (item VARCHAR, channel VARCHAR, rule VARCHAR, field VARCHAR, detail VARCHAR)")
        rows = []
        for r in items:
            for k, ch in CHANNELS.items():
                found = repair.issues_for(r, ch)
                state[r["id"]][k]["initial"] = found
                rows += [[r["id"], k, i["rule"], i["field"], i["detail"]] for i in found]
        if rows:
            db.executemany("INSERT INTO issues VALUES (?,?,?,?,?)", rows)
        return len(rows), f"{len(rows)} rule violations across {len(CHANNELS)} channels"

    _timed(assets, "validated", len(items) * len(CHANNELS), validate)

    ai_calls: list[tuple[str, str]] = []
    ai_by_item: dict[str, list[dict]] = {}

    def fix():
        for per in state.values():
            for k, st in per.items():
                ch, row = CHANNELS[k], st["row"]
                for _ in range(4):
                    done = True
                    for iss in repair.issues_for(row, ch):
                        if iss["rule"] in repair.DETERMINISTIC:
                            field, fn = repair.DETERMINISTIC[iss["rule"]]
                            new = fn(row)
                            if new and new != row[field]:
                                st["fixes"].append({"rule": iss["rule"], "field": field, "before": row[field], "after": new})
                                row = repair.apply(row, field, new)
                                done = False
                    if done:
                        break
                st["row"] = row
        jobs: list[tuple[str, str, str]] = []
        for rid, per in state.items():
            for k, st in per.items():
                for iss in repair.issues_for(st["row"], CHANNELS[k]):
                    f = repair.AI_RULES.get(iss["rule"])
                    j = (rid, k if f == "title" else "google", f)
                    if f and j not in jobs:
                        jobs.append(j)
        ai_calls.extend((j[0], j[2]) for j in jobs)
        if use_model:
            with ThreadPoolExecutor(max_workers=3) as ex:
                futs = [(j, ex.submit(repair.propose, state[j[0]][j[1]]["row"], j[2], CHANNELS[j[1]], not offline, visitor))
                        for j in jobs[:AI_CAP]]
            for (rid, k, f), fut in futs:
                rec = fut.result()
                ai_by_item.setdefault(rid, []).append(rec)
                if rec["applied"] is not None:
                    for kk in [k] if f == "title" else list(CHANNELS):
                        state[rid][kk]["row"] = repair.apply(state[rid][kk]["row"], f, rec["applied"])
        n = sum(len(st["fixes"]) for per in state.values() for st in per.values())
        a = sum(1 for recs in ai_by_item.values() for r in recs if r["applied"] is not None)
        return n + a, f"{n} deterministic fixes, {a} validated proposals applied" if use_model else f"{n} deterministic fixes; AI step off"

    _timed(assets, "repaired", len(items) * len(CHANNELS), fix)

    delivered: dict[str, list[dict]] = {k: [] for k in CHANNELS}

    def deliver():
        db.execute("CREATE TABLE outcome (item VARCHAR, channel VARCHAR, status VARCHAR)")
        rows = []
        for rid, per in state.items():
            for k, st in per.items():
                st["remaining"] = repair.issues_for(st["row"], CHANNELS[k])
                status = "held" if st["remaining"] else ("pass" if not st["initial"] else "fixed")
                st["status"] = status
                rows.append([rid, k, status])
                if not st["remaining"]:
                    delivered[k].append(st["row"])
        db.executemany("INSERT INTO outcome VALUES (?,?,?)", rows)
        return sum(len(v) for v in delivered.values()), "held items are not sent"

    _timed(assets, "delivered", len(items) * len(CHANNELS), deliver)

    summary = {k: {"pass": 0, "fixed": 0, "held": 0} for k in CHANNELS}
    for ch, status, n in db.execute("SELECT channel, status, count(*) FROM outcome GROUP BY ALL").fetchall():
        summary[ch][status] = n
    db.close()

    ai = [r for recs in ai_by_item.values() for r in recs]
    tiers = {(r["tier"], r["label"]) for r in ai if r["tier"]}
    return {
        "assets": assets, "summary": summary,
        "items": [{"id": rid, "title": items[i]["title"], "mapping": mapping[rid], "ai": ai_by_item.get(rid, []), "channels": {k: {
            "status": st["status"], "initial": st["initial"], "fixes": st["fixes"], "remaining": st["remaining"],
            "after": {f: st["row"][f] for f in ("title", "description", "price", "availability", "category")}}
            for k, st in per.items()}} for i, (rid, per) in enumerate(state.items())],
        "ai": {"enabled": bool(use_model), "gateway": bool(use_model and not offline and repair.llm.enabled()), "jobs": len(ai_calls),
               "capped": max(0, len(ai_calls) - AI_CAP) if use_model else 0,
               "model_proposals": sum(1 for r in ai if r["source"] == "model"),
               "rules_proposals": sum(1 for r in ai if r["source"] == "rules"),
               "rejected": sum(1 for r in ai for a in r["attempts"] if not a["ok"]),
               "tiers": sorted(f"{t}: {lbl}" for t, lbl in tiers)},
        "delivered": {k: [feed_line(r) for r in v] for k, v in delivered.items()},
        "total_value": round(math.fsum(float(r["price"].split()[0]) for r in delivered["google"]), 2),
    }


def feed_line(r: dict) -> str:
    out = io.StringIO()
    csv.writer(out, delimiter="\t", lineterminator="").writerow([r["id"], r["title"], r["price"], r["availability"], r["category"]])
    return out.getvalue()
