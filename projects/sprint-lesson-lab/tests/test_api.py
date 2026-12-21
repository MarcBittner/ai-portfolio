def test_health(client):
    r = client.get("/health").json()
    assert r["status"] == "ok" and r["sprints"] == 3 and r["teams"] == 3


def test_catalog_and_pages(client):
    c = client.get("/api/catalog").json()
    assert len(c["sprints"]) == 3 and len(c["cells"]) == 4
    assert "Sprint lesson lab" in client.get("/").text


def test_unknown_ids_404(client):
    assert client.get("/api/sprint/nope").status_code == 404
    assert client.get("/api/team/nope").status_code == 404
    assert client.post("/api/lecture/run", json={"cell": "nope"}).status_code == 404


def test_lecture_cells_return_source_and_output(client):
    for cell in ("chunk", "bm25", "rerank", "eval"):
        r = client.post("/api/lecture/run", json={"cell": cell}).json()
        assert "def " in r["code"] and r["output"]
    ev = client.post("/api/lecture/run", json={"cell": "eval"}).json()["output"]
    assert ev["reranked"]["mrr"] >= ev["bm25"]["mrr"]


def test_note_without_gateway_uses_labelled_template(client):
    n = client.post("/api/note", json={"kind": "team", "id": "birch"}).json()
    assert n["tier"] == "offline" and "template" in n["label"] and "Not ready" in n["text"]
    assert client.post("/api/note", json={"kind": "sprint", "id": "nope"}).status_code == 404
