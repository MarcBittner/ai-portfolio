from fastapi.testclient import TestClient

from graphpath import api, cypher, evaluate, llm, retrieve

client = TestClient(api.app)


def test_health_and_page():
    assert client.get("/health").json()["ok"] is True
    assert "Graph RAG path tracer" in client.get("/").text


def test_two_hop_graph_beats_text():
    r = client.post("/api/ask", json={"question": "Which products depend on Orrin Electronics?"}).json()
    assert r["graph"]["values"] == ["Electric Mower EM-9", "Irrigation Pump IP-40", "Trench Digger TD-5"]
    assert r["text"]["values"] == []
    assert all(p["nodes"][0] == "Orrin Electronics" and len(p["nodes"]) == 3 for p in r["graph"]["paths"])


def test_reverse_and_three_hop():
    res = cypher.run("MATCH (p:Product {name:'Irrigation Pump IP-40'})<-[:PART_OF]-(:Component)<-[:SUPPLIES]-(:Supplier)-[:LOCATED_IN]->(x:Region) RETURN DISTINCT x.name")
    assert res["ok"] and res["values"] == ["Malaysia", "Ohio", "Taiwan"]


def test_anchor_in_middle():
    res = cypher.run("MATCH (x:Supplier)-[:SUPPLIES]->(c:Component {name:'sensor harness'})-[:PART_OF]->(p:Product) RETURN x.name")
    assert res["ok"] and res["values"] == ["Orrin Electronics"]


def test_validator_refusals():
    cases = {
        "MATCH (s:Supplier {name:'Kestrel Alloys'}) DETACH DELETE s": "read-only",
        "MATCH (s:Supplier {name:'Kestrel Alloys'})-[:PART_OF]->(x:Product) RETURN x.name": "PART_OF runs",
        "MATCH (s:Supplier {name:'Nobody'})-[:SUPPLIES]->(x:Component) RETURN x.name": "not in the graph",
        "MATCH (s:Vendor {name:'Kestrel Alloys'})-[:SUPPLIES]->(x:Component) RETURN x.name": "unknown label",
        "MATCH (c:Component)-[:PART_OF]->(x:Product) RETURN x.name": "0 named",
        "MATCH (s:Supplier {name:'Kestrel Alloys'})-[:SUPPLIES]->(x:Component) RETURN y.name": "RETURN y",
    }
    for q, why in cases.items():
        r = client.post("/api/query", json={"query": q}).json()
        assert r["ok"] is False, q
        assert any(why in c["detail"] for c in r["checks"] if not c["ok"]), (q, r["checks"])


def test_grounding_flags_off_path_and_missing():
    res = cypher.run("MATCH (s:Supplier {name:'Kestrel Alloys'})-[:SUPPLIES]->(x:Component) RETURN x.name")
    good = retrieve.grounding("Kestrel Alloys supplies the steel drive shaft and the titanium hinge pin.", res)
    assert all(c["ok"] for c in good)
    bad = retrieve.grounding("Kestrel Alloys supplies the steel drive shaft and the polymer gasket.", res)
    assert [c["ok"] for c in bad] == [False, False]


def test_model_query_rejected_then_rules(monkeypatch):
    replies = iter([{"text": "MATCH (s:Supplier {name:'Orrin Electronics'})-[:PART_OF]->(x:Product) RETURN x.name", "tier": "fallback", "label": "m"},
                    {"text": "MATCH (n) DETACH DELETE n", "tier": "fallback", "label": "m"},
                    {"text": "Fine.", "tier": "fallback", "label": "m"}])
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: next(replies))
    g = retrieve.graph_answer("Which products depend on Orrin Electronics?", use_model=True)
    assert [a["by"] for a in g["attempts"]] == ["model", "model", "rules"]
    assert g["source"] == "rules" and len(g["values"]) == 3
    assert g["answer_by"] == "template"


def test_model_query_accepted_and_answer_checked(monkeypatch):
    replies = iter([{"text": "```cypher\nMATCH (s:Supplier {name:'Tamsin Seals'})-[:SUPPLIES]->(x:Component) RETURN DISTINCT x.name\n```", "tier": "free", "label": "m"},
                    {"text": "Tamsin Seals supplies the hydraulic seal kit.", "tier": "free", "label": "m"}])
    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: next(replies))
    g = retrieve.graph_answer("Which components does Tamsin Seals supply?", use_model=True)
    assert g["source"] == "model" and g["answer_by"] == "model" and g["values"] == ["hydraulic seal kit"]


def test_no_gateway_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    g = retrieve.graph_answer("Which products depend on Orrin Electronics?", use_model=True)
    assert g["source"] == "rules" and "No model gateway" in g["notes"][0]


def test_eval_graph_all_pass():
    r = evaluate.run()
    for k, s in r["summary"].items():
        if "text" not in k:
            assert s["pass"] == s["n"], k
    assert r["summary"]["two-hop · text top-3"]["pass"] < r["summary"]["two-hop · graph"]["pass"]
