from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from handover.main import app

client = TestClient(app)


def do(case, action, **args):
    r = client.post("/api/do", json={"case": case, "action": action, "args": args})
    return r.status_code, r.json()


def walk(case_id):
    got = client.post("/api/start", json={"id": case_id}).json()
    for action, args in (("pick", {"field": "seats", "value": 150}), ("pick", {"field": "billing", "value": "signed"}),
                         ("promise", {"value": "import their old folders before go-live", "answer": "keep"})):
        _, got = do(got["case"], action, **args)
    _, got = do(got["case"], "approve", name="Priya", code=got["view"]["code"])
    _, got = do(got["case"], "run")
    assert got["view"]["stage"] == "check"
    return do(got["case"], "run")[1]


def test_the_guided_path_ends_with_one_project():
    got = walk("deal-1")
    assert got["view"]["stage"] == "done" and got["view"]["left"]["projects"] == 1 and got["view"]["plain"] == {"projects": 2}


def test_many_visitors_at_once_each_keep_their_own_handover():
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(walk, [f"deal-{i}" for i in range(16)]))
    assert [g["case"]["ledger"][0]["key"].split(":")[0] for g in got] == [f"deal-{i}" for i in range(16)]


def test_refusals_are_told_in_words():
    got = client.post("/api/start", json={"id": "d"}).json()
    code, said = do(got["case"], "run")
    assert code == 409 and "Nothing is written until" in said["detail"]
    assert do(got["case"], "dance")[0] == 409
    assert client.post("/api/start", json={"id": "d", "docs": []}).status_code == 422
    assert client.post("/api/do", content="x" * 1_500_001).status_code == 413


def test_papers_without_facts_ask_for_every_field():
    docs = [{"id": "a", "name": "Note", "text": "Lunch was good."}]
    v = client.post("/api/start", json={"id": "d", "docs": docs}).json()["view"]
    assert len(v["questions"]) == 8 and v["stage"] == "decide"


def test_the_sample_opens_without_the_model_and_the_model_is_asked_on_request(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    got = client.post("/api/start", json={"id": "d"}).json()
    assert got["case"]["read_by"] == "rules" and got["case"]["dropped"] == [] and got["view"]["model"]
    _, got = do(got["case"], "read")
    assert got["case"]["dropped"] == ["The model did not answer, so built-in word rules read the documents."]


def test_the_largest_papers_can_be_answered_too(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    docs = [{"id": f"p{i}", "name": "Note", "text": ("We will send item " + str(i) + "x é a@b.c.\n") * 380} for i in range(6)]
    docs[0]["text"] = "\n".join(f"We will deliver part {i} soon" for i in range(100)) + "\n" + "日" * 8000
    got = client.post("/api/start", json={"id": "d", "docs": docs}).json()
    for q in got["view"]["questions"]:
        if q["id"].startswith("promise:"):
            code, got = do(got["case"], "promise", value=q["options"][0]["value"], answer="keep")
            assert code == 200, got


def test_a_damaged_saved_handover_is_told_in_words():
    case = client.post("/api/start", json={"id": "d"}).json()["case"]
    r = client.post("/api/view", json={**case, "old": 1})
    assert r.status_code == 422 and "Reset sample data" in r.json()["detail"]
