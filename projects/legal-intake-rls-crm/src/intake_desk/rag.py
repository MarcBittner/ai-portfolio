"""Retrieval over the firm's own playbook with PostgreSQL full-text search. Row-level security keeps it to one firm."""
from __future__ import annotations

from . import rules, trace
from .pg import Session


def retrieve(s: Session, firm_id: str, text: str, case_type: str | None, k: int = 3) -> list[dict]:
    terms = rules.keywords(text)
    if case_type:
        terms += [t.split()[0] for t in rules.TERMS[case_type] if t.replace(" ", "").replace("-", "").isalpha()][:6]
    terms = sorted({t for t in terms if t.isalpha()})
    if not terms:
        return []
    q = " | ".join(terms)
    with trace.span("retrieve", "playbook full-text search", terms=len(terms)):
        rows = s.rows(
            "select p.id, p.slug, p.case_type, p.title, p.body, ts_rank_cd(p.tsv, query) as rank "
            "from playbook p, to_tsquery('english', %s) query where p.firm_id = %s and p.tsv @@ query "
            "order by rank desc, p.id limit %s", q, firm_id, k)
    return [{"id": r["id"], "slug": r["slug"], "case_type": r["case_type"], "title": r["title"],
             "body": r["body"], "rank": round(float(r["rank"]), 3)} for r in rows]
