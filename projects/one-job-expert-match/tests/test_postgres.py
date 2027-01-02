"""The 20 held-out requirements through PostgreSQL with pgvector, with the same recursive query.

Runs when PGVECTOR_URL points to a database where the extension can be created; skipped otherwise.
"""
import os
from pathlib import Path

import pytest

from onejob import engine, evaluate, graph, search
from onejob.corpus import corpus

URL = os.environ.get("PGVECTOR_URL")
pytestmark = pytest.mark.skipif(not URL, reason="no PostgreSQL with pgvector given")
SCHEMA = Path(__file__).parent.parent / "production" / "schema.sql"


class Postgres:
    def __init__(self, cursor):
        self.cursor = cursor

    def candidates(self, kind):
        self.cursor.execute(graph.CANDIDATES.replace("%", "%%").replace("?", "%s"), (kind,))
        return self.cursor.fetchall()

    def above(self, job):
        return engine_graph.above(job)


engine_graph = engine.graph()


def test_postgres_gives_the_same_people(monkeypatch):
    psycopg = pytest.importorskip("psycopg")
    c = corpus()
    index = search.Search(c.jobs)
    expected = {}
    for sol in evaluate.HELD_OUT:
        for req in c.requirements(sol):
            expected[sol, req["number"]] = [p["id"] for p in engine.decide(req, sol)["all_experts"]]
    assert len(expected) == 20
    with psycopg.connect(URL) as db, db.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS nodes, links, facts, jobs")
        cur.execute(SCHEMA.read_text())
        nodes, links, facts = graph.rows(c)
        cur.executemany("INSERT INTO nodes VALUES (%s,%s,%s)", nodes)
        cur.executemany("INSERT INTO links VALUES (%s,%s,%s)", links)
        cur.executemany("INSERT INTO facts VALUES (%s,%s,%s)", facts)
        cur.executemany("INSERT INTO jobs VALUES (%s,%s,%s,%s)", [
            (k, j["person"], j["text"], str(index.vectors["jobs"][k])) for k, j in c.jobs.items()])
        monkeypatch.setattr(engine, "graph", lambda: Postgres(cur))
        for (sol, number), people in expected.items():
            req = next(r for r in c.requirements(sol) if r["number"] == number)
            assert [p["id"] for p in engine.decide(req, sol)["all_experts"]] == people, (sol, number)
        # Exact search by cosine distance, with no approximate index.
        query = engine.query_of(c.requirements("s1")[0])
        cur.execute("SELECT job FROM jobs ORDER BY embedding <=> %s::vector, job LIMIT 10", (str(index.embed(query)),))
        assert [r[0] for r in cur.fetchall()] == index.meaning(query)[:10]
