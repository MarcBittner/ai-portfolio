"""Person, job, office, department, sector, kind of work and impact level as nodes and links in SQLite."""
import sqlite3

from .corpus import BROADER

# The same text runs in PostgreSQL (production/), with %s for the parameter.
CANDIDATES = """
WITH RECURSIVE
 wanted(kind) AS (
   SELECT 'kind:' || CAST(? AS text)
   UNION SELECT l.src FROM links l JOIN wanted w ON l.dst = w.kind AND l.rel = 'narrower_than'),
 up(job, node) AS (
   SELECT src, dst FROM links WHERE rel = 'served'
   UNION SELECT up.job, l.dst FROM up JOIN links l ON l.src = up.node AND l.rel IN ('part_of', 'in_sector'))
SELECT f.job, f.n,
       (SELECT min(substr(up.node, 8)) FROM up WHERE up.job = f.job AND up.node LIKE 'sector:%') AS sector
FROM facts f JOIN wanted w ON w.kind = 'kind:' || f.kind
ORDER BY f.job, f.n
"""
ABOVE = """
WITH RECURSIVE up(node, depth) AS (
   SELECT dst, 1 FROM links WHERE src = ? AND rel = 'served'
   UNION SELECT l.dst, up.depth + 1 FROM up JOIN links l ON l.src = up.node AND l.rel IN ('part_of', 'in_sector'))
SELECT node FROM up ORDER BY depth
"""


def office_ids(agencies: dict) -> dict[str, str]:
    ids = {}
    for d in agencies["departments"]:
        ids[d["name"]] = "department:" + d["name"]
    for o in agencies["offices"]:
        for name in [o["name"], *o.get("formerly", [])]:
            ids[name] = "office:" + o["name"]
    return ids


def rows(c):
    """The node and link rows, so that SQLite and PostgreSQL are filled from one place."""
    ids = office_ids(c.agencies)
    nodes = {(node, node.split(":")[0], node.split(":", 1)[1]) for node in ids.values()}
    links = set()
    for d in c.agencies["departments"]:
        nodes.add((f"sector:{d['sector']}", "sector", d["sector"]))
        links.add((ids[d["name"]], f"sector:{d['sector']}", "in_sector"))
    for o in c.agencies["offices"]:
        links.add((ids[o["name"]], ids[o["part_of"]], "part_of"))
    for child, parent in BROADER.items():
        links.add((f"kind:{child}", f"kind:{parent}", "narrower_than"))
    facts = []
    for p in c.people:
        nodes.add((p["id"], "person", p["name"]))
        for job in p["jobs"]:
            nodes.add((job["id"], "job", job["role"]))
            links.add((p["id"], job["id"], "held"))
            links.add((job["id"], ids[job["office"]], "served"))
            for n, f in enumerate(c.facts.get(job["id"], [])):
                facts.append((job["id"], n, f["kind"]))
                links.add((job["id"], f"kind:{f['kind']}", "did"))
                nodes.add((f"kind:{f['kind']}", "kind", f["kind"]))
                if f["impact"]:
                    nodes.add((f"level:{f['impact']}", "standard", f"{f['impact']} impact"))
                    links.add((job["id"], f"level:{f['impact']}", "at_level"))
    return sorted(nodes), sorted(links), facts


class Graph:
    def __init__(self, c):
        nodes, links, facts = rows(c)
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.executescript(
            "CREATE TABLE nodes(id TEXT PRIMARY KEY, type TEXT, name TEXT);"
            "CREATE TABLE links(src TEXT, dst TEXT, rel TEXT); CREATE INDEX links_src ON links(src, rel);"
            "CREATE INDEX links_dst ON links(dst, rel); CREATE TABLE facts(job TEXT, n INTEGER, kind TEXT);")
        self.db.executemany("INSERT OR IGNORE INTO nodes VALUES (?,?,?)", nodes)
        self.db.executemany("INSERT INTO links VALUES (?,?,?)", links)
        self.db.executemany("INSERT INTO facts VALUES (?,?,?)", facts)
        self.db.commit()

    def candidates(self, kind: str):
        """(job, fact number, sector) for each fact of this kind or a narrower one, over ALL jobs."""
        return self.db.execute(CANDIDATES, (kind,)).fetchall()

    def above(self, job: str) -> list[str]:
        return [row[0] for row in self.db.execute(ABOVE, (job,))]
