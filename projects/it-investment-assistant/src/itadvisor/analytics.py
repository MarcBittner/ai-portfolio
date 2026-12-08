"""Spend questions answered by SQL on an in-memory column store (DuckDB). The SQL is shown next to the result."""

from __future__ import annotations

import duckdb

QUERIES = {
    "Spend by transformation objective (shared platforms split evenly)": """
SELECT coalesce(o.objective, '(no objective)') AS objective,
       round(sum(a.annual_cost / greatest(n.k, 1)))::BIGINT AS annual_usd,
       count(DISTINCT a.id) AS systems
FROM assets a
LEFT JOIN serves o ON o.id = a.id
LEFT JOIN (SELECT id, count(*) AS k FROM serves GROUP BY id) n ON n.id = a.id
GROUP BY 1 ORDER BY 2 DESC""",
    "Spend by recommended action": """
SELECT action, count(*) AS systems, sum(annual_cost)::BIGINT AS annual_usd, sum(change_cost)::BIGINT AS change_usd
FROM assets GROUP BY action ORDER BY annual_usd DESC""",
}


def run(recs: list[dict]) -> list[dict]:
    con = duckdb.connect(":memory:", config={"enable_external_access": False, "threads": 1, "memory_limit": "64MB"})
    try:
        con.execute("CREATE TABLE assets(id TEXT, action TEXT, annual_cost BIGINT, change_cost BIGINT)")
        con.execute("CREATE TABLE serves(id TEXT, objective TEXT)")
        con.executemany("INSERT INTO assets VALUES (?,?,?,?)",
                        [(r["id"], r["action"], r["annual_cost"], r["change_cost"]) for r in recs])
        serves = [(r["id"], o) for r in recs for o in r["objectives"]]
        if serves:
            con.executemany("INSERT INTO serves VALUES (?,?)", serves)
        out = []
        for title, sql in QUERIES.items():
            cur = con.execute(sql)
            out.append({"title": title, "sql": sql.strip(), "columns": [d[0] for d in cur.description],
                        "rows": [list(r) for r in cur.fetchall()]})
        return out
    finally:
        con.close()
