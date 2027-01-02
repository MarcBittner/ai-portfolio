import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from yearplan import app, count, generate

DATA = Path(__file__).resolve().parents[1] / "data"
client = TestClient(app.app)


def plan(choice):
    answer = client.post("/api/plan", json={"choice": choice})
    assert answer.status_code == 200
    return answer.json()


def test_health_and_the_first_screen():
    assert client.get("/health").status_code == 200
    assert "Made-up college, made-up programs, people and prices." in client.get("/").text
    assert [p["kind"] for p in client.get("/api/start").json()["programs"]] == ["fundraising", "admissions"]


def test_the_sentence_says_money_and_work():
    assert plan("admissions")["sentence"].startswith("Keep the admissions program: next year costs $")
    assert plan("both")["losing"] == []


def test_a_choice_outside_the_three_is_refused():
    assert client.post("/api/plan", json={"choice": "neither"}).status_code == 422


def test_changing_one_row_of_a_file_changes_the_page(tmp_path, monkeypatch):
    before = plan("admissions")
    shutil.copytree(DATA / "college", tmp_path / "college")
    path = tmp_path / "college" / "programs.csv"
    path.write_text(path.read_text().replace(",28800,", ",30000,"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(app, "practice_count", lambda: before["count"])
    assert plan("admissions")["total_budget"] == before["total_budget"] + 1200


def test_the_count_on_the_page_equals_a_fresh_run():
    assert plan("both")["count"] == count.run(DATA)


def test_a_piece_without_a_trace_is_missed():
    assert count.run(DATA)["full"]["missed"] > 0


@pytest.mark.parametrize("folder", ["college", "practice", "truth"])
def test_the_committed_records_are_what_the_generator_writes(tmp_path, folder):
    generate.main(tmp_path)
    for path in (DATA / folder).rglob("*.csv"):
        assert (tmp_path / path.relative_to(DATA)).read_bytes() == path.read_bytes(), path
