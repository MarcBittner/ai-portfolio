"""The hard rule: the pointer moves only when every city passes."""

import shutil

import psycopg
import pytest
from fastapi.testclient import TestClient

from citygate import cities as city_files
from citygate import db
from citygate.api import create_app

FIXED = {"city": "harbor", "cut": "words40", "keep_tables": True, "synonyms": ["street=front", "cars=parking"],
         "search": "meaning", "rerank": False}  # fmt: skip
AS_FILED = {**FIXED, "keep_tables": False, "synonyms": []}


@pytest.fixture(scope="module")
def app():
    return create_app()


@pytest.fixture
def client(app):
    with TestClient(app) as client:
        yield client


def city(state, key):
    return next(c for c in state["board"] if c["key"] == key)


def test_the_first_visit_has_three_cities_live_and_one_not_ready(client):
    state = client.get("/api/state").json()
    assert [c["key"] for c in state["board"] if c["live"]] == ["brackenford", "quillmoor", "tessmere"]
    assert all(c["passed"] for c in state["board"] if c["live"]), state["board"]
    harbor = city(state, "harbor")
    assert (harbor["live"], harbor["missed"], harbor["total"]) == (False, 3, 8), harbor["questions"]
    assert "cut apart" in harbor["reason"]
    assert harbor["cut_piece"]["parts"]
    assert state["example"]["refused"] and state["version"] == 1


def test_a_red_release_keeps_the_city_off_and_the_version_unmoved(client):
    client.get("/api/state")
    state = client.post("/api/release", json=AS_FILED).json()
    assert state["last"]["ok"] is False and state["version"] == 1
    assert not city(state, "harbor")["live"]


def test_a_green_release_switches_the_city_on_and_roll_back_takes_it_off(client):
    client.get("/api/state")
    state = client.post("/api/release", json=FIXED).json()
    assert state["last"]["ok"], city(state, "harbor")["questions"]
    assert city(state, "harbor")["live"] and state["version"] == 2 and state["can_roll_back"]
    assert "25 feet" in state["example"]["answer"] and state["example"]["served"]
    assert client.post("/api/ask", json={"as_city": "harbor", "question": "How tall may a building be in W?"}).is_success

    state = client.post("/api/rollback").json()
    assert state["version"] == 1 and not city(state, "harbor")["live"] and not state["can_roll_back"]
    assert client.post("/api/rollback").status_code == 409


def test_the_shared_change_helps_the_new_city_breaks_an_old_one_and_is_refused(client):
    client.get("/api/state")
    state = client.post("/api/shared").json()
    effect = {e["name"]: (e["before"], e["after"]) for e in state["last"]["effect"]}
    assert effect["Harbor"] == (3, 2), effect
    assert effect["Brackenford"] == (0, 1), effect
    assert state["last"]["ok"] is False and state["version"] == 1 and state["shared"] == {"bar": "two"}
    assert city(state, "brackenford")["passed"] and state["last"]["broken"][0]["name"] == "Brackenford"


def test_the_amended_section_wins_and_the_page_is_told(client):
    question = "How large may an accessory apartment be in district RA?"
    result = client.post("/api/ask", json={"as_city": "tessmere", "question": question}).json()
    assert "850" in result["answer"] and "600" not in str(result["pieces"])
    assert "amended in March 2026" in result["note"]


def test_one_city_asking_for_another_citys_district_gets_nothing(client):
    result = client.post(
        "/api/ask", json={"as_city": "quillmoor", "question": "What is the front setback in zone NR?"}
    ).json()
    assert result["refused"] and result["other"] == {"city": "Brackenford", "seen": 0, "held": result["other"]["held"]}
    assert result["other"]["held"] > 0


def test_a_city_that_is_not_live_serves_nothing_and_input_is_checked(client):
    assert client.post("/api/ask", json={"as_city": "harbor", "question": "How tall?"}).status_code == 409
    assert client.post("/api/ask", json={"as_city": "quillmoor", "question": "x" * 201}).status_code == 422
    assert client.post("/api/release", json={**FIXED, "synonyms": ["a=b"]}).status_code == 422
    assert client.post("/api/release", json={**FIXED, "city": "quillmoor"}).status_code == 422
    assert client.post("/api/release", json={**FIXED, "cut": "words7"}).status_code == 422


def test_two_visitors_do_not_see_each_others_changes(app):
    with TestClient(app) as one:
        one.post("/api/release", json=FIXED)
        other = TestClient(app)
        other.app_state = one.app_state
        assert city(other.get("/api/state").json(), "harbor")["live"] is False
        assert city(one.get("/api/state").json(), "harbor")["live"] is True


def test_reset_brings_back_the_first_visit(client):
    client.post("/api/release", json=FIXED)
    state = client.post("/api/reset").json()
    assert state["version"] == 1 and not city(state, "harbor")["live"] and state["last"] is None


def test_a_new_city_is_two_files_and_no_code(tmp_path):
    shutil.copytree(city_files.CITIES_DIR, tmp_path / "cities")
    folder = tmp_path / "cities" / "lindenport"
    folder.mkdir()
    (folder / "code.txt").write_text("1.1 Height\nIn district A no building may be taller than 22 feet.\n")
    (folder / "city.toml").write_text(
        "name = 'Lindenport'\nstate = 'waiting'\nunits = 'feet'\n"
        "heading = '^(?P<id>\\d+\\.\\d+)\\s+(?P<title>.+)$'\ndistricts = { A = [] }\n"
        "[settings]\ncut = 'section'\nkeep_tables = true\nsynonyms = []\nsearch = 'both'\nrerank = true\n"
        "[[questions]]\nask = 'How tall may a building be in district A?'\nsection = '1.1'\nvalue = '22 feet'\n"
    )
    with TestClient(create_app(city_files.load_cities(tmp_path / "cities"))) as client:
        board = client.get("/api/state").json()["board"]
    lindenport = next(c for c in board if c["key"] == "lindenport")
    assert lindenport["passed"] and not lindenport["live"], lindenport


@pytest.mark.parametrize("question", ["     ", "!!!", "a\u0000bc", "'); DROP TABLE chunks; --"])
def test_odd_questions_never_break_the_server(client, question):
    response = client.post("/api/ask", json={"as_city": "quillmoor", "question": question})
    assert response.status_code in (200, 422), response.text


def test_old_visitors_are_forgotten(app, monkeypatch):
    monkeypatch.setattr(db, "KEEP_VISITORS", 2)
    with TestClient(app) as client:
        for _ in range(5):
            client.cookies.clear()
            client.get("/api/state")
        with psycopg.connect(db.owner_url()) as conn:
            assert conn.execute("SELECT count(*) FROM visits").fetchone()[0] <= 3
            assert conn.execute("SELECT count(DISTINCT space) FROM chunks").fetchone()[0] <= 3
