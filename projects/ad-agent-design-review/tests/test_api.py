import pytest
from fastapi.testclient import TestClient

from designreview.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def post(path, **body):
    return client.post(f"/api/{path}", json=body)


def samples():
    return client.get("/api/start").json()["designs"]


def test_the_guided_path():
    text = samples()[0]
    r = post("review", text=text).json()
    assert r["state"] == "blocked" and len(r["findings"]) == 6
    assert post("replay", text=text).json()["count"] == 8
    fixed = post("edit", text=text, add=r["advice"]["adds"], remove=r["advice"]["removes"]).json()["text"]
    after = post("review", text=fixed).json()
    assert after["state"] == "ready" and after["metrics"]["p95_ms"] == 3630
    assert len(after["weak"]) == 2
    assert post("replay", text=fixed).json()["breaches"] == []
    tight = post("edit", text=text, limits={"p95_ms": 3000}).json()["text"]
    r = post("review", text=tight).json()
    assert r["advice"]["state"] == "limits" and r["advice"]["nearest"][0]["needs"] == 3630


def test_record_names_the_contract_of_each_control():
    text = samples()[0]
    before = post("record", text=text).text
    assert "Decision: do not ship" in before and "Reason codes only" in before
    adds = post("review", text=text).json()["advice"]["adds"]
    after = post("record", text=post("edit", text=text, add=adds).json()["text"]).text
    assert "Decision: may ship" in after and "The memory key contains the caller's organisation" in after


def test_roadmap_reacts_to_weeks_and_built():
    texts = samples()
    r = post("roadmap", designs=texts, horizon=52).json()
    assert r["order"][0]["use"] == "caller_identity" and r["popular_usd"] < r["value_usd"]
    slow = post("roadmap", designs=texts, horizon=52, weeks={"caller_identity": 20}).json()
    assert slow["order"][0]["use"] != "caller_identity"
    built = post("roadmap", designs=texts, horizon=52, built=["caller_identity"]).json()
    assert built["value_usd"] > r["value_usd"]


def test_bad_input_is_a_422_in_words():
    for path, body in (("review", {"text": "a: ["}), ("replay", {"text": ""}), ("record", {"text": "x"}),
                       ("edit", {"text": samples()[0], "add": [{"at": "nope", "use": "approval"}]}),
                       ("roadmap", {"designs": ["junk"]}), ("review", {"text": samples()[0], "built": ["magic"]}),
                       ("roadmap", {"designs": samples(), "weeks": {"approval": -1}}), ("draft", {"notes": ""}),
                       ("review", {})):
        r = client.post(f"/api/{path}", json=body)
        assert r.status_code == 422, (path, r.text)
        assert r.json()["problems"] and all(isinstance(p, str) for p in r.json()["problems"])
    assert client.post("/api/review", content=b"x" * 900_000).status_code == 413


def test_a_design_built_to_be_slow_is_answered():
    import time
    steps = "".join(f"  - {{id: r{i}, read: creative_text, holds: [buyer, other_buyers, viewers], codes: [A]}}\n" for i in range(18))
    ids = ", ".join(f"r{i}" for i in range(18))
    text = (f"name: big\nasks: buyer\nsteps:\n{steps}  - {{id: mem, memory: shared, from: [m]}}\n"
            f"  - {{id: m, model: large-global, from: [{ids}, mem]}}\n  - {{id: a, act: change_bid, from: [m]}}\n"
            "  - {id: o, reply: caller, from: [m]}\n")
    for path, body in (("review", {"text": text}), ("roadmap", {"designs": [text]}), ("record", {"text": text})):
        t = time.time()
        r = client.post(f"/api/{path}", json=body)
        assert r.status_code in (200, 422) and time.time() - t < 8, path


def test_health():
    assert client.get("/health").json()["status"] == "ok"
