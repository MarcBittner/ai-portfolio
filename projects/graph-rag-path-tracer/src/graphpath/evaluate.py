"""Hand-labelled questions. Expected answers were written from the notes by hand, not produced by
the code under test. Prints per-class pass counts for text retrieval and for the graph path."""

import sys

from . import retrieve

CASES = [
    ("one-hop", "Which components does Kestrel Alloys supply?", ["steel drive shaft", "titanium hinge pin"]),
    ("one-hop", "Which customers hold contracts for the Electric Mower EM-9?", ["Halvorsen Farms", "Marlow Parks Department"]),
    ("one-hop", "Which region does Tamsin Seals ship from?", ["Germany"]),
    ("two-hop", "Which products depend on Orrin Electronics?", ["Electric Mower EM-9", "Irrigation Pump IP-40", "Trench Digger TD-5"]),
    ("two-hop", "Which customers are exposed if the hydraulic seal kit is short?", ["Granite Ridge Construction", "Redline Rentals"]),
    ("two-hop", "Which suppliers does the Electric Mower EM-9 rely on?", ["Corvid Magnetics", "Orrin Electronics"]),
    ("two-hop", "Which components does Halvorsen Farms depend on?", ["cast pump housing", "motor controller board", "permanent magnet rotor",
                                                                   "polymer gasket", "sensor harness"]),
    ("three-hop", "Which regions does the Irrigation Pump IP-40 depend on?", ["Malaysia", "Ohio", "Taiwan"]),
    ("three-hop", "Which customers are exposed to Corvid Magnetics?", ["Granite Ridge Construction", "Halvorsen Farms", "Marlow Parks Department"]),
    ("three-hop", "Which suppliers does Redline Rentals rely on?", ["Kestrel Alloys", "Orrin Electronics", "Tamsin Seals"]),
]

QUERIES = [
    ("refused", "MATCH (s:Supplier {name:'Kestrel Alloys'}) DETACH DELETE s", False),
    ("refused", "MATCH (s:Supplier {name:'Kestrel Alloys'})-[:PART_OF]->(x:Product) RETURN x.name", False),
    ("refused", "MATCH (s:Supplier {name:'Acme Corp'})-[:SUPPLIES]->(x:Component) RETURN x.name", False),
    ("refused", "MATCH (c:Component)-[:PART_OF]->(x:Product) RETURN x.name", False),
    ("refused", "MATCH (p:Product {name:'Compact Loader CL-200'})-[:PART_OF]->(x:Component) RETURN x.name", False),
    ("accepted", "MATCH (p:Product {name:'Compact Loader CL-200'})<-[:PART_OF]-(x:Component) RETURN DISTINCT x.name", True),
]


def run() -> dict:
    rows, summary = [], {}
    for cls, q, expected in CASES:
        t = retrieve.text_retrieval(q)["values"]
        g = retrieve.graph_answer(q, use_model=False)["values"]
        for method, got in (("text top-3", t), ("graph", g)):
            ok = sorted(got) == sorted(expected)
            rows.append({"class": cls, "method": method, "case": q, "expected": ", ".join(sorted(expected)), "got": ", ".join(got) or "(none)", "pass": ok})
            s = summary.setdefault(f"{cls} · {method}", {"n": 0, "pass": 0})
            s["n"] += 1
            s["pass"] += ok
    for cls, q, want in QUERIES:
        res = retrieve.graph_answer("", use_model=False, query=q)
        ok = res["ok"] == want
        why = "; ".join(c["detail"] for c in res["checks"] if not c["ok"]) or "ran"
        rows.append({"class": cls, "method": "validator", "case": q, "expected": "accepted" if want else "refused", "got": why, "pass": ok})
        s = summary.setdefault(f"{cls} · validator", {"n": 0, "pass": 0})
        s["n"] += 1
        s["pass"] += ok
    return {"summary": summary, "rows": rows}


def main() -> int:
    r = run()
    for k, s in r["summary"].items():
        print(f"{k:28} {s['pass']}/{s['n']}")
    graph_ok = all(s["pass"] == s["n"] for k, s in r["summary"].items() if "text" not in k)
    return 0 if graph_ok else 1


if __name__ == "__main__":
    sys.exit(main())
