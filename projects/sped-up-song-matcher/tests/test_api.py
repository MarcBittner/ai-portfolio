import json
from pathlib import Path

from fastapi.testclient import TestClient

from songmatch.app import app
from songmatch.judge import verdict

client = TestClient(app)
RESULT = json.loads((Path(__file__).parent.parent / "data" / "results.json").read_text())


def clip(piece, speed, key):
    return next(c for c in RESULT["clips"] if (c["piece"], c["speed"], c["key"]) == (piece, speed, key))


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Ask both" in client.get("/").text


def test_start_counts_the_grid_from_the_clips():
    start = client.get("/api/start").json()
    cell = next(c for c in start["grid"] if (c["speed"], c["key"]) == (110, 2))
    for method in ("fp", "net"):
        right = sum(
            verdict(clip(p, 110, 2)[method], p, RESULT["bars"][method]) == "right" for p in range(1, 21)
        )
        assert cell[method] == right
    assert cell["tried"] == 20
    assert len(start["pieces"]) == 20


def test_ask_answers_with_the_recorded_scores_and_the_rule():
    for speed, key in ((100, 0), (80, -4), (125, 4)):
        answer = client.get(f"/api/ask?piece=3&speed={speed}&key={key}").json()
        for method in ("fp", "net"):
            recorded = clip(3, speed, key)[method]
            assert answer[method]["score"] == recorded["score"]
            assert answer[method]["verdict"] == verdict(recorded, 3, RESULT["bars"][method])
            expected = None if answer[method]["verdict"] == "none" else recorded["named"]
            assert answer[method]["named"] == expected


def test_sound_is_the_clip_that_was_listened_to():
    response = client.get("/api/sound/3/110/2")
    assert response.headers["content-type"] == "audio/mpeg"
    assert len(response.content) == clip(3, 110, 2)["bytes"]


def test_values_that_were_never_recorded_are_refused_and_the_next_request_works():
    assert client.get("/api/ask?piece=3&speed=103&key=0").status_code == 422
    assert client.get("/api/ask?piece=99&speed=100&key=0").status_code == 422
    assert client.get("/api/ask?piece=x&speed=100&key=0").status_code == 422
    assert client.get("/api/sound/3/100/9").status_code == 404
    assert client.get("/api/ask?piece=3&speed=100&key=0").status_code == 200
