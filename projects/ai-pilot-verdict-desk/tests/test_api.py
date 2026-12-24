import pytest
from fastapi.testclient import TestClient

from pilotdesk.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def book():
    s = client.get("/api/sample").json()
    return {"log": None, "pilots": s["pilots"], "settings": s["settings"]}


def decide(book):
    r = client.post("/api/decide", json=book)
    assert r.status_code == 200, r.text
    return r.json()


def pilot(d, start):
    return next(p for p in d["pilots"] if p["name"].startswith(start))


def test_the_guided_path_through_the_sample(book):
    d = decide(book)
    assert {p["name"].split()[0]: p["verdict"] for p in d["pilots"]} == {
        "Prior": "test", "Level": "fix", "Nursing": "test", "Fax": "go", "Appeal": "stop"}
    level = pilot(d, "Level")
    assert level["overall"]["status"] == "within"
    assert [g["group"] for g in level["groups"] if g["status"] == "worse"] == ["Under 21"]

    next(p for p in book["pilots"] if p["name"].startswith("Level"))["left_out"] = ["Under 21"]
    after = decide(book)
    assert pilot(after, "Level")["verdict"] == "go" and after["head"]["backed_hours"] > d["head"]["backed_hours"]

    assert [r["pilot"].split()[0] for r in d["reads"]] == ["Nursing"]
    chart = next(p for p in book["pilots"] if p["name"].startswith("Prior"))
    chart["yearly_cost"] = pilot(d, "Prior")["pays_below_cost"] - 1
    assert [r["pilot"].split()[0] for r in decide(book)["reads"]] == ["Prior", "Nursing"]


def test_the_sample_claims_do_not_all_hold(book):
    text = client.get("/api/sample").json()["claims"]["Prior authorization chart summary"]
    r = client.post("/api/claims", json={"book": book, "pilot": "Prior authorization chart summary", "text": text}).json()
    assert [(c["kind"], c["verdict"]) for c in r["claims"]] == [
        ("minutes", "too_high"), ("percent", "too_high"), ("hours", "too_high"), ("dollars", "too_high"), ("quality", "not_shown")]
    assert r["reader"] == "rules"


def test_the_sample_can_be_downloaded_and_sent_back_as_your_own(book):
    log = client.get("/api/sample/log.csv").text
    read = client.post("/api/log/read", json={"log": log}).json()
    assert read["rows"] == 8800 and read["skipped"] == [] and len(read["pilots"]) == 5
    assert decide(book | {"log": log}) == decide(book)


def test_refusals_are_plain_words(book):
    assert "no such" in client.post("/api/claims", json={"book": book, "pilot": "x", "text": "Saves 3 minutes."}).json()["errors"][0]
    r = client.post("/api/log/read", json={"log": "pilot,dob\nx,1\n"})
    assert r.status_code == 422 and "Remove the column dob" in r.json()["errors"][0]
    book["pilots"][0]["annual_cases"] = 0
    r = client.post("/api/decide", json=book)
    assert r.status_code == 422 and "annual cases" in r.json()["errors"][0]
    assert client.post("/api/decide", json=book | {"pilots": []}).status_code == 422
    assert client.post("/api/decide", content=b"{", headers={"content-type": "application/json"}).status_code == 422
    assert client.post("/api/log/read", content=b"x" * 3_100_000).status_code == 413


def test_two_visitors_do_not_see_each_other(book):
    other = book | {"settings": {"limit_points": 1, "reads_per_week": 10}}
    first = decide(book)
    assert decide(other) != first and decide(book) == first
