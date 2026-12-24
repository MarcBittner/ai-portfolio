"""Turns a metric, a split, a period and filters into SQL, using only what semantic.yml defines."""
import datetime as dt
import math
import re
import time
from pathlib import Path

import yaml

from . import data

LAYER = yaml.safe_load((Path(__file__).parent / "semantic.yml").read_text())
METRICS, SPLITS, FILTERS, ROLES = LAYER["metrics"], LAYER["splits"], LAYER["filters"], LAYER["roles"]
PERIODS = (4, 13)


class Denied(Exception):
    pass


def window(weeks):
    end = data.TODAY - dt.timedelta(days=1)
    return end - dt.timedelta(days=weeks * 7 - 1), end


def scope(role, filters):
    """The role's own lab is added here, below every caller, so no screen or tool can leave it out."""
    if role not in ROLES:
        raise ValueError("unknown role")
    filters = {k: v for k, v in (filters or {}).items() if v}
    for key, value in filters.items():
        if key not in FILTERS or value not in FILTERS[key]:
            raise ValueError("not a defined filter")
    own = ROLES[role]["lab"]
    if own:
        if filters.get("lab", own) != own:
            raise Denied(f"{ROLES[role]['label']} can only see {own}.")
        filters["lab"] = own
    return filters


def query(warehouse, role, metric, split="week", weeks=4, filters=None):
    if metric not in METRICS or split not in SPLITS or weeks not in PERIODS:
        raise ValueError("not a defined metric, split or period")
    filters = scope(role, filters)
    allowed = ROLES[role]["metrics"]
    if allowed != "all" and metric not in allowed:
        raise Denied(f"{ROLES[role]['label']} cannot see {METRICS[metric]['label'].lower()}.")
    start, end = window(weeks)
    column = f"date '{start}' + (date_diff('day', date '{start}', order_date) // 7 * 7)::int" if split == "week" else split
    where = "order_date between ? and ?" + "".join(f" and {key} = ?" for key in sorted(filters))
    params = [start, end] + [filters[key] for key in sorted(filters)]
    value = METRICS[metric]["sql"]
    sql = (f"select {column} as {split}, {value} as {metric}\nfrom {LAYER['table']}\nwhere {where}\n"
           f"group by 1\norder by {'1' if split == 'week' else '2 desc'}")
    began = time.perf_counter()
    rows = warehouse.rows(sql, params)
    total = warehouse.rows(f"select {value} from {LAYER['table']} where {where}", params)[0][0]
    return {
        "metric": metric, "label": METRICS[metric]["label"], "means": METRICS[metric]["means"],
        "format": METRICS[metric]["format"], "split": split, "split_label": SPLITS[split]["label"], "weeks": weeks,
        "filters": filters, "from": str(start), "to": str(end), "rows": [[str(k), v] for k, v in rows],
        "total": total, "sql": sql, "params": [str(p) for p in params],
        "ms": round((time.perf_counter() - began) * 1000, 1), "published_at": warehouse.published_at,
    }


def words_in(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def search_tickets(warehouse, role, query_text, filters=None, limit=5):
    """BM25 over the ticket notes the role is allowed to read."""
    filters = scope(role, {k: v for k, v in (filters or {}).items() if k in ("lab", "supplier")})
    where = " where " + " and ".join(f"{key} = ?" for key in sorted(filters)) if filters else ""
    rows = warehouse.rows(f"select ticket_id, po_id, opened, lab, supplier, topic, note from published.tickets{where}",
                          [filters[key] for key in sorted(filters)])
    docs = [words_in(f"{r[5]} {r[5]} {r[6]}") for r in rows]
    mean = sum(map(len, docs)) / len(docs) if docs else 1
    skip = {"the", "a", "an", "from", "is", "are", "why", "what", "about", "with", "for", "of", "to", "and", "our"}
    terms = set(words_in(query_text)) - skip
    terms |= {"late", "delivery"} if terms & {"delayed", "delay", "delays", "late"} else set()
    seen = {t: sum(t in d for d in docs) for t in terms}
    scored = []
    for row, doc in zip(rows, docs, strict=True):
        score = sum(
            math.log(1 + (len(docs) - seen[t] + 0.5) / (seen[t] + 0.5))
            * doc.count(t) * 2.2 / (doc.count(t) + 1.2 * (0.25 + 0.75 * len(doc) / mean))
            for t in terms if t in doc)
        if score > 0:
            scored.append((score, row[2], row))
    scored.sort(reverse=True)
    topics = {}
    for _, _, row in scored:
        topics[row[5]] = topics.get(row[5], 0) + 1
    fields = ("ticket", "po", "opened", "lab", "supplier", "topic", "note")
    return {
        "filters": filters, "searched": len(rows), "matched": len(scored),
        "topics": sorted(topics.items(), key=lambda t: -t[1]),
        "tickets": [dict(zip(fields, [str(v) for v in row], strict=True)) for _, _, row in scored[:limit]],
    }
