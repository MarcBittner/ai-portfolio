import pytest

from surveyweight.app import KEEP_RUNS, create_app

ALL = ["age_group", "gender", "region", "education"]


@pytest.fixture
def client(tmp_path):
    return create_app(str(tmp_path / "t.db")).test_client()


def run(client, variables=ALL, cap=5):
    return client.post("/api/runs", json={"variables": variables, "cap": cap})


def test_weighting_moves_the_answer_toward_the_population(client):
    body = run(client).get_json()
    heard = body["results"][0]
    assert heard["weighted"] < heard["unweighted"] - 0.02
    for c in body["composition"]:
        assert c["weighted"] == pytest.approx(c["population"], abs=0.005)


def test_outreach_list_is_ordered_by_people_not_reached(client):
    run_id = run(client).get_json()["id"]
    body = client.get(f"/api/runs/{run_id}/outreach?question=heard").get_json()
    gaps = [(1 - r["share_yes"]) * r["population_share"] for r in body["rows"]]
    assert gaps == sorted(gaps, reverse=True)
    assert len(gaps) == 16
    assert "GROUP BY" in body["sql"]


def test_method_note_matches_the_run(client):
    body = run(client, ["age_group"]).get_json()
    note = client.get(f"/api/runs/{body['id']}/note.md").text
    assert "Raked to population shares for age." in note
    assert f"effective sample {body['effective_n']:.0f}" in note


@pytest.mark.parametrize("payload", [
    {"variables": ["income"], "cap": 5}, {"variables": ALL, "cap": 0}, {"variables": ALL, "cap": "5"},
    {"variables": "age_group", "cap": 5}, [1],
])
def test_bad_requests_are_refused(client, payload):
    assert client.post("/api/runs", json=payload).status_code == 400


def test_unknown_question_and_run(client):
    run_id = run(client).get_json()["id"]
    assert client.get(f"/api/runs/{run_id}/outreach?question=1;--").status_code == 400
    assert client.get("/api/runs/999").status_code == 404
    assert client.get("/api/nothing").status_code == 404


def test_old_runs_are_dropped(client):
    for _ in range(KEEP_RUNS + 2):
        run(client, [], 5)
    assert client.get("/api/runs/1").status_code == 404
    assert len(client.get("/api/runs").get_json()) == 10


def test_restart_reuses_the_database(tmp_path):
    path = str(tmp_path / "t.db")
    create_app(path)
    assert create_app(path).test_client().get("/health").status_code == 200
