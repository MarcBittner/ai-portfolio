from chartmatrix import api, llm


def test_pages_and_endpoints(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "test matrix" in client.get("/").text
    assert client.get("/api/matrix").json()["total"] == 6
    assert client.get("/api/pr").json()["new_failures"]
    assert len(client.get("/api/issues").json()) == 5


def test_check_rejects_bad_input(client):
    assert client.post("/api/check", json={"profile": "nope", "values": ""}).status_code == 404
    assert client.post("/api/check", json={"profile": "eks", "values": "bogus: 1"}).status_code == 422


def test_triage_offline_is_labelled(client):
    r = client.post("/api/triage", json={"text": "mssql pod on my raspberry pi k3s: exec format error"}).json()
    assert r["tier"] == "offline" and r["match"]["check"] == "arch"


def _model(monkeypatch, reply):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "_gateway", lambda prompt, visitor: (reply, "fallback", "small model"))
    return llm.triage("mssql pod on my raspberry pi k3s: exec format error", api.candidates())


def test_model_pick_is_used_when_listed(monkeypatch):
    r = _model(monkeypatch, "PICK: A\nREPLY: The database image is x86 only. Use an external database.")
    assert r["picked_by"] == "model" and r["match"]["check"] == "arch" and r["reply"].startswith("The database image")


def test_short_model_answer_form_is_read(monkeypatch):
    r = _model(monkeypatch, "A: The database image is x86 only.\nB: Something else.")
    assert r["picked_by"] == "model" and r["reply"] == "The database image is x86 only."


def test_model_pick_outside_the_list_is_dropped(monkeypatch):
    assert _model(monkeypatch, "PICK: Z\nREPLY: hm")["picked_by"] == "keyword match"


def test_invented_number_is_rejected(monkeypatch):
    r = _model(monkeypatch, "PICK: A\nREPLY: Upgrade to version 9999.")
    assert "9999" not in r["reply"] and "rejected" in r["label"]
