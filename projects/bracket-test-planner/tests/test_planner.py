from fastapi.testclient import TestClient

from bracket_planner import engine
from bracket_planner.api import app

client = TestClient(app)
START = engine.start_set()


def test_model_is_sure_near_results_and_says_so_elsewhere():
    before = engine.Model(engine.catalogue()[0]).predict()[1]
    after = engine.fitted(START).predict()[1]
    assert all(after[i] < 0.3 for i in START)
    assert max(after) > 1.0 and all(a <= b + 1e-9 for a, b in zip(after, before, strict=True))


def test_band_is_honest_on_untested_brackets():
    shares = []
    for run in range(1, 7):
        ids = engine.start_set(run)
        mean, sd = engine.fitted(ids, run).predict()
        true = engine.catalogue()[1]
        rest = [i for i in range(engine.CATALOGUE) if i not in ids]
        shares.append(sum(abs(true[i] - mean[i]) <= 1.96 * sd[i] for i in rest) / len(rest))
    assert 0.9 <= sum(shares) / len(shares) <= 0.99


def test_each_rule_picks_what_its_name_says():
    mean, sd, done = [1.0, 5.0, 2.0, 4.0], [0.1, 0.1, 3.0, 1.5], {0}
    assert engine.pick("best", mean, sd, done) == 1
    assert engine.pick("unsure", mean, sd, done) == 2
    assert engine.pick("balanced", mean, sd, done) == 3


def test_a_rule_spends_the_budget_on_new_brackets():
    chosen = client.post("/api/pick", json={"tested": START, "rule": "balanced", "count": 10}).json()["chosen"]
    assert len(set(chosen)) == 10 and not set(chosen) & set(START)
    state = client.post("/api/state", json={"tested": START + chosen}).json()
    assert len(state["results"]) == 15 and len(state["map"]["sd"]) == 15 * 13


def test_balanced_finds_strong_brackets_sooner_than_most_uncertain():
    race = engine.race()
    assert race["balanced"]["found"][8] > race["unsure"]["found"][8] + 0.2
    for rule in engine.RULES:
        assert race[rule]["found"] == sorted(race[rule]["found"])


def test_random_split_score_is_too_good_and_batch_split_is_not():
    leak = engine.leak()
    assert leak["random"]["r2"] > 0.85
    assert leak["batch"]["r2"] < 0.5
    assert abs(leak["batch"]["r2"] - leak["fresh"]["r2"]) < abs(leak["random"]["r2"] - leak["fresh"]["r2"]) / 2


def test_note_reports_what_was_run():
    first = client.post("/api/note", json={"tested": START}).json()["note"]
    assert "0 more" in first and "Not checked yet" in first and "What to test next" in first
    chosen = engine.campaign("best", 2, START)
    later = client.post("/api/note", json={"tested": START + chosen, "leak_seen": True}).json()["note"]
    assert f"#{chosen[1]}" in later and "holding out whole batches" in later


def test_bad_requests_are_refused():
    for tested in ([], START + [START[0]], START + [engine.CATALOGUE], list(range(21))):
        assert client.post("/api/state", json={"tested": tested}).status_code == 422
    assert client.post("/api/pick", json={"tested": START, "rule": "x", "count": 1}).status_code == 422


def test_page_and_health_answer():
    assert client.get("/health").json() == {"ok": True}
    assert "guided tour" in client.get("/").text
