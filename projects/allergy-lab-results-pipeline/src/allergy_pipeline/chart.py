"""Read side: patient chart, clinic summary in SQL, and retrieval with citations."""

import math
import re
import sqlite3
from collections import Counter

from . import aws
from .catalog import ALLERGENS

REVIEW_CLASS = 3


def query(pk: str, prefix: str = "") -> list[dict]:
    kwargs = {"KeyConditionExpression": "pk = :pk", "ExpressionAttributeValues": {":pk": pk}, "ConsistentRead": True}
    if prefix:
        kwargs["KeyConditionExpression"] += " AND begins_with(sk, :p)"
        kwargs["ExpressionAttributeValues"][":p"] = prefix
    return aws.table().query(**kwargs)["Items"]


def patients() -> list[dict]:
    return [{"mrn": p["sk"], "name": p["name"]} for p in query("PATIENTS")]


def chart(mrn: str) -> dict | None:
    items = query(f"PAT#{mrn}")
    profile = next((i for i in items if i["sk"] == "PROFILE"), None)
    if profile is None:
        return None
    history: dict[str, list[dict]] = {}
    for item in items:
        if item["sk"].startswith("RESULT#"):
            history.setdefault(item["code"], []).append(item)
    rows = []
    for code, series in history.items():
        series.sort(key=lambda r: r["collected"])
        last, previous = series[-1], series[-2] if len(series) > 1 else None
        name, kind = ALLERGENS[code]
        rows.append(
            {
                "code": code,
                "allergen": name,
                "kind": kind,
                "value": float(last["value"]),
                "ige_class": int(last["ige_class"]),
                "collected": last["collected"],
                "previous": float(previous["value"]) if previous else None,
                "review": int(last["ige_class"]) >= REVIEW_CLASS,
                "message_id": last["message_id"],
            }
        )
    rows.sort(key=lambda r: -r["value"])
    notes = [{"date": i["date"], "text": i["text"]} for i in items if i["sk"].startswith("NOTE#")]
    return {"mrn": mrn, "name": profile["name"], "birth_date": profile["birth_date"], "results": rows, "notes": notes}


def clinic_summary() -> list[dict]:
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE result (mrn TEXT, code TEXT, collected TEXT, value REAL)")
    for patient in patients():
        for item in query(f"PAT#{patient['mrn']}", "RESULT#"):
            db.execute("INSERT INTO result VALUES (?,?,?,?)", (patient["mrn"], item["code"], item["collected"], float(item["value"])))
    rows = db.execute(
        """
        WITH latest AS (
          SELECT mrn, code, value, ROW_NUMBER() OVER (PARTITION BY mrn, code ORDER BY collected DESC) AS n FROM result
        )
        SELECT code, COUNT(*) AS tested, SUM(value >= 0.35) AS positive, MAX(value) AS highest
        FROM latest WHERE n = 1 GROUP BY code ORDER BY positive DESC, tested DESC, code
        """
    ).fetchall()
    db.close()
    return [{"allergen": ALLERGENS[c][0], "tested": t, "positive": p, "highest": h} for c, t, p, h in rows]


STOP = frozenset(
    """a an and any are at be been did do does for from had has have her his in is it me of on or patient show tell
    that the their them there to was were what when which who with""".split()  # noqa: SIM905
)


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words if w not in STOP]


def passages(record: dict) -> list[dict]:
    out = []
    for r in record["results"]:
        verdict = "sensitised positive" if r["value"] >= 0.35 else "negative not sensitised"
        head = f"{r['allergen']} {r['kind']} specific IgE {r['value']:g} kU/L"
        text = f"{head}, class {r['ige_class']}, {verdict}, collected {r['collected']}."
        out.append({"source": f"lab message {r['message_id']}", "text": text})
    out += [{"source": f"clinic note {n['date']}", "text": n["text"]} for n in record["notes"]]
    return out


def ask(record: dict, question: str, limit: int = 4) -> dict:
    """BM25 over this patient's passages only. No passage with a matching word means no answer."""
    docs = passages(record)
    bags = [Counter(tokens(d["text"])) for d in docs]
    words = set(tokens(question))
    average = sum(sum(b.values()) for b in bags) / max(len(bags), 1)
    scored = []
    for doc, bag in zip(docs, bags, strict=True):
        score = 0.0
        for word in words:
            seen = sum(word in b for b in bags)
            if bag[word]:
                idf = math.log(1 + (len(bags) - seen + 0.5) / (seen + 0.5))
                score += idf * bag[word] * 2.2 / (bag[word] + 1.2 * (0.25 + 0.75 * sum(bag.values()) / average))
        if score > 0:
            scored.append((score, doc))
    scored.sort(key=lambda pair: -pair[0])
    hits = [doc for _, doc in scored[:limit]]
    return {
        "question": question,
        "found": bool(hits),
        "passages": hits,
        "message": "" if hits else "Nothing in this patient's records mentions that, so no answer is given.",
    }
