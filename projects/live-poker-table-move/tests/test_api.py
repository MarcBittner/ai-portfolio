import random

from fastapi.testclient import TestClient

from tablemove import api, release, report, servers
from tablemove.api import app
from tablemove.log import Log

client = TestClient(app)


def move(choice):
    response = client.post("/api/move", json={"choice": choice})
    assert response.status_code == 200
    return response.json()


def test_the_figures_in_the_sentence_are_the_runs():
    r = move("between")
    assert r["sentence"] == (
        f"Move {r['tables_moved']} tables between two hands: done in {report.duration(r['done'] - r['press'])}, "
        f"0 hands lost, and players wait {r['wait_after']} seconds after a click instead of {r['wait_before']}. "
        f"Until their table had moved, {r['slow_clicks']:,} clicks still waited more than 2 seconds."
    )
    assert r["tables_moved"] == len(r["moved"])
    assert r["minutes"][14] > 2 > r["minutes"][-1]


def test_the_api_gives_no_card_of_a_running_hand_and_no_deck(monkeypatch):
    log = Log()
    table = servers.Table(1, log.open_table(1, "A"))
    servers.deal(log, table, 0.0, random.Random(3), late_entry=True)
    monkeypatch.setitem(api._logs, "now", log)
    view = client.get("/api/tables/1?choice=now")
    assert view.status_code == 200 and view.json()["running"]["to_act"]
    assert not any(card in view.text for card in table.hand.deck)
    for path in ("/api/decks", "/api/decks/1", "/api/tables/1/deck", "/api/log"):
        assert client.get(path).status_code == 404


def test_a_moved_table_still_shows_its_last_five_hands():
    r = move("now")
    view = client.get(f"/api/tables/{r['moved'][0]}?choice=now").json()
    assert len(view["last_hands"]) == 5 and view["server"] != r["slow"]


def test_bad_input_is_refused():
    assert client.post("/api/move", json={"choice": "tomorrow"}).status_code == 422
    for number in (0, 999, 10**30):
        assert client.get(f"/api/tables/{number}?choice=now").status_code == 422
    assert client.get("/health").json() == {"ok": True}


def test_the_release_waits_for_a_quiet_hour_with_no_tournament():
    assert report.release_line().endswith("no tournament is running: Monday, 3 AM.")
    # Room for fewer players pushes the hour past the night; an empty room still waits for the tournament.
    assert release.first_quiet_hour(900) == ("Monday", 4)
    assert release.first_quiet_hour(10_000) == ("Monday", 3)
    assert release.first_quiet_hour(100) is None
