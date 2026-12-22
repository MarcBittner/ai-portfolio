from fastapi.testclient import TestClient

from menurank import retention, service
from menurank.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Weekly menu retention ranker" in client.get("/").text


def test_model_beats_popularity_on_an_unseen_week():
    rows = {r["ranker"]: r for r in client.get("/api/evaluation").json()["rows"]}
    assert rows["Personalized model"]["ndcg"] > rows["Most popular first"]["ndcg"] + 0.1
    assert rows["Most popular first"]["recall"] > rows["Random order"]["recall"]


def test_training_never_reads_the_test_week():
    s = service.get()
    assert s.past.shape[1] == service.TEST_WEEK


def test_menu_respects_the_cuisine_cap():
    body = client.get("/api/subscribers/12?per_cuisine=2").json()
    cuisines = [d["cuisine"] for d in body["personal"]]
    assert len(cuisines) == 8
    assert max(map(cuisines.count, cuisines)) <= 2


def test_small_test_does_not_ship_and_large_test_does():
    small = client.get("/api/experiment?per_arm=50&seed=1").json()
    large = client.get("/api/experiment?per_arm=2500&seed=1").json()
    assert not small["verdict"].startswith("Ship")
    assert large["verdict"].startswith("Ship") and large["lift"] > 0


def test_identical_menus_show_no_lift():
    s = service.get()
    out = retention.experiment(s.world, s.popular, s.popular, service.TEST_WEEK, 2500, seed=1)
    assert not out["verdict"].startswith("Ship")


def test_cold_start_follows_the_liked_dishes():
    s = service.get()
    liked = [d["id"] for d in s.world.dishes if d["cuisine"] == "Japanese" and d["id"] not in set(s.menu.tolist())][:4]
    ranked = client.post("/api/cold-start", json={"liked": liked}).json()["ranked"]
    on_menu = sum(s.world.dishes[i]["cuisine"] == "Japanese" for i in s.menu)
    assert sum(d["cuisine"] == "Japanese" for d in ranked) >= min(2, on_menu)
    assert client.post("/api/cold-start", json={"liked": []}).status_code == 422
