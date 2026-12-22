"""Regression set: hand-labelled expected evidence and causes for each incident, per retrieval mode, plus gate traps."""
import uuid

from iei import data, gate, pipeline, retrieval


def run_case(app, incident: str, mode: str) -> dict:
    inc = pipeline.INCIDENTS[incident]
    cfg = {"configurable": {"thread_id": f"eval-{uuid.uuid4().hex}"}}
    s = app.invoke({"incident": incident, "mode": mode, "use_model": False}, cfg)
    got = {h["id"] for h in s["hits"]}
    threads = {t["id"] for t in s["threads"]}
    want_d, want_t = set(inc["expect_docs"]), set(inc["expect_threads"])
    app.checkpointer.delete_thread(cfg["configurable"]["thread_id"])
    return {"evidence_found": len(want_d & got), "evidence_expected": len(want_d), "retrieved": len(got),
            "causes_found": len(want_t & threads), "causes_expected": len(want_t), "missed": sorted(want_d - got)}


def traps() -> list[dict]:
    texts = {i: d["text"] for i, d in retrieval.BY_ID.items()}
    got = {"E-02", "E-03"}
    cases = [
        ("Sound statement", "The order did not list the tie breaker.", ["E-03"], True),
        ("No citation", "The bus was still energized.", [], False),
        ("Cites a record it never retrieved", "The diagram was out of date.", ["E-04"], False),
        ("Invents a figure", "The bus was live for 45 minutes.", ["E-02"], False),
        ("Blames a person", "The technician was careless.", ["E-03"], False),
    ]
    out = []
    for name, statement, cites, should_pass in cases:
        problems = gate.check(statement, cites, got, texts)
        out.append({"case": name, "statement": statement, "expected": "pass" if should_pass else "reject",
                    "got": "reject" if problems else "pass", "why": "; ".join(problems)})
    return out


def run() -> dict:
    app = pipeline.build()
    rows = [{"incident": i["id"], "mode": m} | run_case(app, i["id"], m) for i in data.INCIDENTS for m in retrieval.MODES]
    return {"retrieval": rows, "gate": traps()}
