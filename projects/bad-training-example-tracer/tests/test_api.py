from fastapi.testclient import TestClient

from tracer.app import META, app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Which examples taught it?" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200


def test_the_first_screen_shows_a_move_the_new_model_deletes():
    body = client.get("/api/start").json()
    assert body["example"]["old"].startswith("Move") and body["example"]["new"].startswith("Delete")
    assert body["proposed"] in body["numbers"]


def test_the_mistake_and_its_repair():
    nothing = client.get("/api/result?left_out=0").json()
    assert nothing["repaired"] == nothing["new"] and nothing["examples"] == []
    assert nothing["new"]["deleted"]["middle"] > nothing["old"]["deleted"]["middle"]
    proposed = client.get(f"/api/result?left_out={META['proposed']}").json()
    assert proposed["repaired"]["deleted"]["middle"] < nothing["new"]["deleted"]["middle"]
    assert proposed["repaired"]["moves_right"]["middle"] > nothing["new"]["moves_right"]["middle"]
    assert len(proposed["examples"]) == META["proposed"]


def test_every_number_offered_has_a_result():
    for k in META["numbers"]:
        body = client.get(f"/api/result?left_out={k}").json()
        assert len(body["examples"]) == k and len(body["ways"]) == 3
        assert "null" not in str(body)


def test_other_numbers_are_refused_in_words():
    response = client.get("/api/result?left_out=41")
    assert response.status_code == 422 and "Choose one of" in response.json()["detail"]
    assert client.get("/api/result?left_out=x").status_code == 422
