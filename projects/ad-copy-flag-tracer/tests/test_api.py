from fastapi.testclient import TestClient

from adtrace.api import app

client = TestClient(app)


def test_page_health_meta():
    assert client.get("/health").json()["status"] == "ok"
    assert "traceable flags" in client.get("/").text
    meta = client.get("/api/meta").json()
    assert len(meta["rules"]) == 8 and "THEN flag" in meta["rules"][0]["logic"]


def test_review_feedback_eval_flow():
    review = client.post("/api/reviews", json={"sample": "card", "ws": "api1"}).json()
    assert [f["rule"] for f in review["flags"]] == ["GEN-GUAR", "FIN-APR", "FIN-FEE", "GEN-SUPER"]
    url = f"/api/reviews/{review['id']}/flags/0/feedback"
    assert client.post(url, json={"verdict": "maybe", "ws": "api1"}).status_code == 422
    assert client.post(url, json={"verdict": "upheld", "ws": "api1"}).json()["flags"][0]["decision"]
    ev = client.get("/api/eval", params={"ws": "api1", "candidate": "apr-v1"}).json()
    assert ev["decision"] == "block" and ev["production"]["feedback_cases"] == 1
    assert client.get("/api/eval", params={"candidate": "nope"}).status_code == 404


def test_own_ad_and_errors():
    r = client.post("/api/reviews", json={"industry": "travel", "text": "Fly from $49, cheaper than rivals."})
    assert {f["rule"] for f in r.json()["flags"]} == {"TRV-PRICE", "GEN-COMP"}
    assert client.post("/api/reviews", json={"industry": "x", "text": "long enough text"}).status_code == 422
    assert client.post("/api/reviews", json={"sample": "nope"}).status_code == 404
    assert client.post("/api/reviews/zzz/flags/0/feedback", json={"verdict": "upheld"}).status_code == 404


def test_translate_endpoint():
    body = {"text": 'Ads with "free trial" must say "cancel anytime".', "should_flag": "Free trial now.",
            "should_pass": "Free trial, cancel anytime.", "engine": "offline"}
    r = client.post("/api/translate", json=body).json()
    assert r["accepted"]
