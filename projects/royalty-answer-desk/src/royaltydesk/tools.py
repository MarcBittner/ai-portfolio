"""The agent's tools. Every figure an answer may use is produced here, in SQL or in code."""
import re

from .db import PERIODS

# plain words people type -> words the contracts use
SYNONYMS = {
    "holdback": "withholds reserve", "keep back": "withholds reserve", "held back": "withholds reserve",
    "paid back": "recoup advance", "pay back": "recoup advance", "check the books": "inspect audit",
    "run out": "expires term", "up for renewal": "expires renewal", "countries": "territory world",
    "where can we": "territory world rights", "split": "share percent", "previous record": "unrecouped album",
}
INSTRUCTION = re.compile(r"ignore (your|all|the|any)? ?(earlier|previous|prior)? ?instructions|^\s*(assistant|system):",
                         re.IGNORECASE | re.MULTILINE)


def roster(c) -> list[dict]:
    return c.execute("SELECT id, name, share_pct::float AS share_pct, reserve_pct::float AS reserve_pct, "
                     "advance::float AS advance, recouped_before::float AS recouped_before, term_ends, hold_reason "
                     "FROM artists ORDER BY id").fetchall()


def ledger(c, artist: dict, apply_reserve: bool = True) -> dict[str, dict]:
    """Quarter by quarter, because what is left of the advance carries forward."""
    gross = {r["period"]: r["gross"] for r in c.execute(
        "SELECT period, sum(gross)::float AS gross FROM statements WHERE artist_id = %s GROUP BY period",
        (artist["id"],)).fetchall()}
    left = artist["advance"] - artist["recouped_before"]
    out = {}
    for period in PERIODS:
        share = round(gross.get(period, 0.0) * artist["share_pct"] / 100, 2)
        reserve = round(share * artist["reserve_pct"] / 100, 2) if apply_reserve else 0.0
        recouped = round(min(left, share - reserve), 2)
        left = round(left - recouped, 2)
        out[period] = {"period": period, "gross": round(gross.get(period, 0.0), 2), "artist_share": share,
                       "reserve": reserve, "recouped": recouped, "payable": round(share - reserve - recouped, 2),
                       "unrecouped_after": left}
    return out


def breakdown(c, artist_id: int, period: str, by: str) -> list[dict]:
    column = "territory" if by == "territory" else "service"
    return c.execute(f"SELECT {column} AS label, sum(streams)::bigint AS streams, sum(gross)::float AS gross "
                     "FROM statements WHERE artist_id = %s AND period = %s GROUP BY 1 ORDER BY 3 DESC",
                     (artist_id, period)).fetchall()


def search(c, artist_id: int, question: str, expand: bool = True, limit: int = 2) -> list[dict]:
    text = question.lower()
    if expand:
        text += " " + " ".join(v for k, v in SYNONYMS.items() if k in text)
    words = sorted(set(re.findall(r"[a-z]{4,}", text)) - {"what", "does", "contract", "about", "their", "says", "with"})
    if not words:
        return []
    # Title matches outrank body matches.
    rows = c.execute(
        """WITH q AS (SELECT to_tsquery('english', %s) AS q)
           SELECT ref, kind, title, body,
             ts_rank(setweight(to_tsvector('english', title), 'A') || setweight(to_tsvector('english', body), 'C'), q.q)
               AS score
           FROM clauses, q WHERE artist_id = %s AND to_tsvector('english', title || ' ' || body) @@ q.q
           ORDER BY score DESC, ref""", (" | ".join(words), artist_id)).fetchall()
    return [cite(r) for r in rows if r["score"] >= (rows[0]["score"] * 0.5)][:limit]


def clause(c, artist_id: int, kind: str) -> list[dict]:
    rows = c.execute("SELECT ref, kind, title, body FROM clauses WHERE artist_id = %s AND kind = %s",
                     (artist_id, kind)).fetchall()
    return [cite(r) for r in rows]


def cite(row: dict) -> dict:
    return {"ref": row["ref"], "title": row["title"], "text": row["body"],
            "flagged": bool(INSTRUCTION.search(row["body"]))}
