import pytest
from fastapi.testclient import TestClient

from movecheck.api import app
from movecheck.cli import main

client = TestClient(app)


def test_health_and_first_page():
    assert client.get("/health").status_code == 200
    assert "Check the move" in client.get("/").text
    assert set(client.get("/api/services").json()) == {"loan-docs", "payoff-quote", "rate-import"}


def test_two_visitors_do_not_see_each_others_choices():
    fixed = client.post("/api/check", json={"service": "loan-docs", "fixes": ["scan-queue"]}).json()
    plain = client.post("/api/check", json={"service": "loan-docs"}).json()
    assert (fixed["breaks"], plain["breaks"]) == (2, 3)


@pytest.mark.parametrize("body", [
    {}, {"service": "x"}, {"service": "loan-docs", "fixes": ["x"]},
    {"service": "loan-docs", "changes": ["x" * 500]},
])
def test_a_wrong_choice_is_refused(body):
    assert client.post("/api/check", json=body).status_code == 422


def test_the_command_line_has_an_exit_code(capsys):
    assert main(["check", "loan-docs"]) == 1
    assert "12 MB" in capsys.readouterr().out
    assert main(["check", "loan-docs", "--fix", "upload-limit", "--fix", "preview-folder",
                 "--fix", "scan-queue"]) == 0
    assert main(["check", "loan-docs", "--change", "bad-indent"]) == 2
