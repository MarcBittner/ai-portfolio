import json

from fastapi.testclient import TestClient

from tablemove import release, report
from tablemove.api import app

client = TestClient(app)


def move(choice):
    response = client.post("/api/move", json={"choice": choice})
    assert response.status_code == 200
    return response.json()


def test_the_figures_in_the_sentence_are_the_runs():
    r = move("between")
    assert r["sentence"] == (
        f"Move {r['tables_moved']} tables between two hands: done in {report.duration(r['done'] - r['press'])}, "
        f"0 hands lost, and players wait {r['wait_after']} seconds after a click instead of {r['wait_before']}."
    )
    assert r["tables_moved"] == len(r["moved"])
    assert r["minutes"][14] > 2 > r["minutes"][-1]


def test_the_page_never_gets_a_card_that_was_not_shown():
    r = move("now")
    running = 0
    for number in r["moved"] + [1, 2, 180]:
        view = client.get(f"/api/tables/{number}?choice=now").json()
        # Only cards of finished hands that were shown or dealt to the board.
        assert set(view) == {"table", "server", "hand_no", "button", "small_blind", "big_blind", "stacks",
                             "running", "last_hands"}
        assert view["running"] is None or set(view["running"]) == {"pot", "board", "to_act"}
        running += view["running"] is not None
    assert "deck" not in json.dumps(view)
    for path in ("/api/decks", "/api/decks/1", "/api/tables/1/deck", "/api/log"):
        assert client.get(path).status_code == 404


def test_bad_input_is_refused():
    assert client.post("/api/move", json={"choice": "tomorrow"}).status_code == 422
    assert client.get("/api/tables/999?choice=now").status_code in (404, 409)
    assert client.get("/health").json() == {"ok": True}


def test_the_release_waits_for_a_quiet_hour_with_no_tournament():
    assert report.release_line().endswith("no tournament is running: Monday, 3 AM.")
    # Room for fewer players pushes the hour past the night; an empty room still waits for the tournament.
    assert release.first_quiet_hour(900) == ("Monday", 4)
    assert release.first_quiet_hour(10_000) == ("Monday", 3)
    assert release.first_quiet_hour(100) is None
