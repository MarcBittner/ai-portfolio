from fastapi.testclient import TestClient

from claimcheck import data, engine
from claimcheck.api import app

client = TestClient(app)


def verdicts(sample):
    body = client.post("/api/review", json=sample).json()
    return {r["kind"]: r["verdict"] for r in body["results"]}, body


def test_polished_deck_does_not_survive_its_own_log():
    got, body = verdicts(data.SAMPLES[0])
    assert got == {"success": "contradicted", "unseen": "contradicted", "latency": "contradicted", "autonomy": "not shown"}
    assert "Do not advance" in body["memo"] and "14 runs left out" in body["memo"]


def test_solid_company_is_supported():
    got, body = verdicts(data.SAMPLES[1])
    assert set(got.values()) == {"supported"}
    assert "Ask the founders" not in body["memo"]


def test_perfect_small_run_shows_nothing():
    assert engine.judge_rate(20, 20, 0.99) == "not shown"


def test_known_intervals():
    low, high = engine.wilson(198, 200)
    assert (round(low, 4), round(high, 4)) == (0.9643, 0.9973)
    low, high = engine.poisson(1)
    assert (round(low, 4), round(high, 3)) == (0.0253, 5.572)
    assert round(engine.poisson(0)[1], 3) == 3.689


def test_trials_needed_is_the_first_that_reaches_the_target():
    n = engine.trials_needed(0.995, 0.99)
    assert engine.wilson(0.995 * n, n)[0] >= 0.99 > engine.wilson(0.995 * (n - 1), n - 1)[0]
    assert engine.trials_needed(0.9, 0.99) is None


def test_wrong_input_names_the_problem():
    r = client.post("/api/review", json={"success": {"claimed_pct": 99, "successes": 5, "trials": 4}})
    assert r.status_code == 422 and "successes cannot be more than trials" in r.text
    assert client.post("/api/review", json={}).status_code == 422


def test_page_and_health():
    assert client.get("/health").json() == {"ok": True}
    assert "Robot claim check" in client.get("/").text
