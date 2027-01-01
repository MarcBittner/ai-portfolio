import re

from fastapi.testclient import TestClient

from leavercheck.main import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    page = client.get("/")
    assert page.status_code == 200 and "Who still has access after their last day?" in page.text
    for name in ("app.js", "style.css", "icon.svg"):
        assert client.get(f"/static/{name}").status_code == 200


def test_the_choice_changes_the_answer_and_one_visitor_does_not_change_another():
    first = client.get("/api/check?level=1").json()
    assert client.get("/api/check?level=3").json()["sentence"] != first["sentence"]
    assert client.get("/api/check?level=1").json() == first


def test_no_internal_field_and_no_empty_word_reaches_the_screen():
    body = client.get("/api/check?level=3").text
    for word in ("employee_number", "sha256", '"numbers"', "undefined", "NaN"):
        assert word not in body
    assert not re.search(r"E1\d{3}", body)


def test_a_choice_that_does_not_exist_is_refused():
    assert client.get("/api/check?level=4").status_code == 422
    assert client.get("/api/evidence.csv?level=0").status_code == 422


def test_the_evidence_downloads_and_is_the_same_twice():
    first = client.get("/api/evidence.csv?level=3")
    assert first.headers["content-type"].startswith("text/csv")
    assert "attachment" in first.headers["content-disposition"]
    assert first.content == client.get("/api/evidence.csv?level=3").content
    # Every leaver against every app of the choice, whether or not an account was found.
    lines = first.text.splitlines()[1:]
    assert len({(x.split(",")[0], x.split(",")[4]) for x in lines}) == 14 * 26


def test_the_figures_come_with_the_page():
    assert [c["level"] for c in client.get("/api/score").json()["choices"]] == [1, 2, 3]
