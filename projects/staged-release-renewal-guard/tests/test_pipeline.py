import sqlite3

import pytest
from fastapi.testclient import TestClient

from releaseguard import api, decide, figures, intake, seed

EVENT = {"id": "e1", "user": 1, "kind": "exposure", "day": 1, "sent": 1, "version": "new", "sub": True,
         "renews_on": 2}


def send(client, *events):
    return client.post("/events", json={"release": "android", "share": 10, "events": list(events)})


def test_an_event_sent_again_is_counted_once(tmp_path):
    client = TestClient(intake.create_app(tmp_path / "e.db"))
    renewal = EVENT | {"id": "e2", "kind": "renewal", "day": 2, "sent": 4}
    assert send(client, EVENT, renewal).json() == {"stored": 2, "duplicates": 0}
    assert send(client, renewal).json() == {"stored": 0, "duplicates": 1}
    new, _old = figures.totals(sqlite3.connect(tmp_path / "e.db"), "android", 10, last_day=6)[-1]
    assert (new.users, new.due, new.renewed) == (1, 1, 1)


def test_a_renewal_counts_only_after_the_renewal_day_and_late_phones(tmp_path):
    client = TestClient(intake.create_app(tmp_path / "e.db"))
    send(client, EVENT | {"renews_on": 5})
    series = figures.totals(sqlite3.connect(tmp_path / "e.db"), "android", 10, last_day=8)
    assert [new.due for new, _ in series] == [0, 0, 0, 0, 0, 0, 1, 1]


def test_an_event_that_has_not_arrived_yet_is_not_counted(tmp_path):
    client = TestClient(intake.create_app(tmp_path / "e.db"))
    send(client, EVENT | {"sent": 3})
    series = figures.totals(sqlite3.connect(tmp_path / "e.db"), "android", 10, last_day=3)
    assert [new.users for new, _ in series] == [0, 0, 1]


@pytest.mark.parametrize("bad", [{"kind": "login"}, {"version": "beta"}, {"day": 0}, {"id": "x" * 100}])
def test_the_intake_refuses_a_bad_event(tmp_path, bad):
    client = TestClient(intake.create_app(tmp_path / "e.db"))
    assert send(client, EVENT | bad).status_code == 422


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    path = tmp_path_factory.mktemp("figures") / "figures.db"
    seed.build(path, scale=0.05, shares=(10,))
    return path


def test_the_seed_goes_through_the_intake_and_resends_are_counted_once(built):
    received, duplicates = sqlite3.connect(built).execute("SELECT sum(stored), sum(duplicates) FROM intake").fetchone()
    assert received > 1000 and duplicates > 0


def test_the_page_and_the_command_give_the_same_verdict(built, capsys):
    client = TestClient(api.create_app(built))
    for release in ("android", "ios", "web"):
        body = client.get("/api/decision", params={"release": release, "day": 8, "share": 10, "margin": 3}).json()
        code = decide.main(["--release", release, "--day", "8", "--db", str(built)])
        assert code == {"go": 0, "stop": 1, "wait": 2}[body["verdict"]]
        assert body["headline"] in capsys.readouterr().out


def test_the_public_app_has_no_write_route_and_refuses_bad_choices(built):
    app = api.create_app(built)
    assert {m for r in app.routes for m in getattr(r, "methods", ())} <= {"GET", "HEAD"}
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/api/decision", params={"release": "tv"}).status_code == 422
    assert client.get("/api/decision", params={"day": 99}).status_code == 422
    assert client.get("/api/decision", params={"share": 10, "margin": 4}).status_code == 422
    assert client.post("/events", json={}).status_code in (404, 405)


def test_a_wrong_command_is_not_mistaken_for_a_verdict(built):
    assert decide.main(["--release", "tv", "--db", str(built)]) == 64
    assert decide.main(["--release", "web", "--db", str(built) + ".missing"]) == 66
