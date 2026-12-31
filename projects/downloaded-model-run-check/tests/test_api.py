from fastapi.testclient import TestClient

from modelcheck.app import app


def visitor():
    return TestClient(app)


def check(c, name):
    return c.post("/api/check", json={"file": name})


def test_convert_adds_a_copy_that_passes_and_keeps_audit_lines():
    c = visitor()
    assert check(c, "doc-tagger.pkl").json()["verdict"] == "refused"
    after = c.post("/api/convert", json={"file": "doc-tagger.pkl"}).json()
    assert after["verdict"] == "allowed" and after["file"] == "doc-tagger.safetensors"
    state = c.get("/api/state").json()
    assert "doc-tagger.safetensors" in [f["name"] for f in state["files"]]
    assert [line.split(" | ")[1] for line in state["audit"]] == ["REFUSED", "CONVERTED", "ALLOWED"]
    assert check(c, "doc-tagger.safetensors").json()["verdict"] == "allowed"
    assert check(c, "doc-tagger.pkl").json()["verdict"] == "refused"


def test_hidden_program_cannot_be_converted():
    c = visitor()
    r = c.post("/api/convert", json={"file": "spam-filter.pkl"})
    assert r.status_code == 409 and "builtins.exec" in r.json()["detail"]
    assert "spam-filter.safetensors" not in [f["name"] for f in c.get("/api/state").json()["files"]]


def test_allowing_a_licence_changes_only_this_visitor_and_reset_undoes_it():
    a, b = visitor(), visitor()
    assert a.post("/api/allow", json={"licence": "cc-by-nc-4.0"}).status_code == 200
    assert check(a, "image-sorter.safetensors").json()["verdict"] == "allowed"
    assert check(b, "image-sorter.safetensors").json()["verdict"] == "refused"
    a.post("/api/reset")
    assert a.get("/api/state").json()["audit"] == []
    assert check(a, "image-sorter.safetensors").json()["verdict"] == "refused"


def test_bad_requests_and_health():
    c = visitor()
    assert check(c, "nothing.pkl").status_code == 404
    assert check(c, "x" * 500).status_code == 422
    assert c.post("/api/allow", json={"licence": "anything"}).status_code == 422
    assert c.post("/api/convert", json={"file": "ticket-router.safetensors"}).status_code == 409
    assert c.get("/health").status_code == 200
    assert "Check this file" in c.get("/").text


def test_visitor_memory_is_capped():
    from modelcheck import app as module

    for _ in range(module.MAX_VISITORS + 5):
        check(visitor(), "ticket-router.safetensors")
    assert len(module.VISITORS) == module.MAX_VISITORS
    c = visitor()
    for _ in range(module.MAX_LINES + 3):
        check(c, "ticket-router.safetensors")
    assert len(c.get("/api/state").json()["audit"]) == module.MAX_LINES
