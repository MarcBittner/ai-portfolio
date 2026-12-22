"""Knowledge graph in Kuzu (embedded, Cypher). Rebuilt in memory at start."""
import threading

import kuzu

from iei import data

_lock = threading.Lock()


def _build() -> kuzu.Connection:
    conn = kuzu.Connection(kuzu.Database(":memory:", buffer_pool_size=64 * 1024 * 1024, max_num_threads=1))
    for q in (
        "CREATE NODE TABLE Incident(id STRING PRIMARY KEY)",
        "CREATE NODE TABLE Asset(id STRING PRIMARY KEY, name STRING)",
        "CREATE NODE TABLE Control(id STRING PRIMARY KEY, name STRING)",
        "CREATE NODE TABLE Doc(id STRING PRIMARY KEY, kind STRING, case_id STRING)",
        "CREATE REL TABLE INVOLVES(FROM Incident TO Asset)",
        "CREATE REL TABLE GOVERNS(FROM Doc TO Asset)",
        "CREATE REL TABLE REQUIRES(FROM Doc TO Control)",
        "CREATE REL TABLE ABOUT(FROM Doc TO Control)",
    ):
        conn.execute(q)
    for k, v in data.ASSETS.items():
        conn.execute("MERGE (a:Asset {id:$id}) SET a.name=$n", {"id": k, "n": v})
    for k, v in data.CONTROLS.items():
        conn.execute("MERGE (c:Control {id:$id}) SET c.name=$n", {"id": k, "n": v})
    for inc in data.INCIDENTS:
        conn.execute("MERGE (i:Incident {id:$id})", {"id": inc["id"]})
        for a in inc["assets"]:
            conn.execute("MATCH (i:Incident {id:$i}), (a:Asset {id:$a}) MERGE (i)-[:INVOLVES]->(a)", {"i": inc["id"], "a": a})
    for d in data.DOCS:
        conn.execute("MERGE (d:Doc {id:$id}) SET d.kind=$k, d.case_id=$c", {"id": d["id"], "k": d["kind"], "c": d["case"]})
        if d["governs"]:
            conn.execute("MATCH (d:Doc {id:$d}), (a:Asset {id:$a}) MERGE (d)-[:GOVERNS]->(a)", {"d": d["id"], "a": d["governs"]})
        for c in d["requires"]:
            conn.execute("MATCH (d:Doc {id:$d}), (c:Control {id:$c}) MERGE (d)-[:REQUIRES]->(c)", {"d": d["id"], "c": c})
        for c in {c for c, _ in d["obs"]}:
            conn.execute("MATCH (d:Doc {id:$d}), (c:Control {id:$c}) MERGE (d)-[:ABOUT]->(c)", {"d": d["id"], "c": c})
    return conn


_conn = _build()

REQUIRED = ("MATCH (:Incident {id:$incident})-[:INVOLVES]->(a:Asset)<-[:GOVERNS]-(p:Doc)-[:REQUIRES]->(c:Control) "
            "RETURN c.id, p.id ORDER BY c.id")
LINKED = ("MATCH (d:Doc)-[:ABOUT]->(c:Control) WHERE c.id IN $controls AND (d.case_id = $incident OR d.case_id = '') "
          "RETURN DISTINCT d.id ORDER BY d.id")


def _rows(query: str, params: dict) -> list[list]:
    with _lock:
        res = _conn.execute(query, params)
        out = []
        while res.has_next():
            out.append(res.get_next())
    return out


def required_controls(incident: str) -> list[tuple[str, str]]:
    return [(c, p) for c, p in _rows(REQUIRED, {"incident": incident})]


def linked_docs(incident: str, controls: list[str]) -> list[str]:
    return [r[0] for r in _rows(LINKED, {"incident": incident, "controls": controls})] if controls else []
