"""The one action of the page, on the results of a real run."""

import pytest
from fastapi.testclient import TestClient

from modelback import app as web
from modelback import count, world


@pytest.fixture(scope="module")
def client(workdir):
    count.write(workdir)
    with TestClient(web.create_app(workdir / "results.json")) as c:
        yield c


def ask(client, night="n1", way="model_code"):
    return client.post("/api/way-back", json={"night": night, "way": way}).json()


def test_health_and_first_page(client):
    assert client.get("/health").status_code == 200
    page = client.get("/").text
    assert "Find the way back" in page and "made up" in page


def test_answer_names_one_version_and_the_newer_ones_passed_over(client):
    got = ask(client)
    assert got["headline"] == "Version 8 can go back in. Versions 9, 10, 11 and 12 cannot."
    assert [p["version"] for p in got["passed_over"]] == [12, 11, 10, 9]
    assert "creatinine" in got["passed_over"][0]["reason"]
    assert got["command"].startswith("terraform ") and "model_version=8" in got["command"]


def test_the_visitors_change_moves_the_answer(client):
    assert ask(client, way="model")["headline"].startswith("Version 9 can")
    assert ask(client, way="model_code_image")["headline"].startswith("Version 7 can")


def test_no_version_fits_names_the_fallback_and_offers_no_command(client):
    got = ask(client, night="n5")
    assert got["headline"] == "No version can safely go back in."
    assert "plain discharge list" in got["sentence"] and got["command"] is None


def test_the_known_miss_is_shown(client):
    got = ask(client, night="n3")
    assert got["chosen"] == 7 and "2 of 1,000" in got["truth"]


def test_sentences_read_well(client):
    one = next(p for p in ask(client, night="n2")["passed_over"] if p["version"] == 8)
    assert "1 of 40 stored example patients gets" in one["status"]
    gone = next(p for p in ask(client, way="model_code_image")["passed_over"] if p["version"] == 8)
    assert gone["status"] == "Does not run." and gone["reason"].startswith("It asks for the column")


def test_audit_record(client):
    record = ask(client)["record"]
    assert record["asked_by"] and record["asked_at"].endswith("UTC")
    assert [v["version"] for v in record["versions"]] == [12, 11, 10, 9, 8]
    assert all(v["approved_by"] and v["checks"] for v in record["versions"])


def test_count_is_served(client):
    got = client.get("/api/start").json()
    assert got["count"]["cases"] == 180 and len(got["nights"]) == len(world.NIGHTS)


@pytest.mark.parametrize("body", [{"night": "n9", "way": "model"}, {"night": "n1", "way": "x" * 500}, {}])
def test_unknown_input_is_refused(client, body):
    assert client.post("/api/way-back", json=body).status_code == 422
