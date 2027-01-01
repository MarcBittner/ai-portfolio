import pytest
from fastapi.testclient import TestClient

from nextdollar.app import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    assert client.get("/health").status_code == 200


def test_the_report_is_held_until_the_double_count_is_settled(client):
    held = client.get("/api/plan").json()
    assert held["ready"] is False
    finding = held["finding"]
    assert finding["kind"] == "copy_without_id" and finding["began"] == "2026-12-10"
    assert len(finding["examples"]) == 3
    b = next(r for r in held["rows"] if r["key"] == "B:paid_social")
    assert b["claimed"] > b["claimed_corrected"] and b["claimed"] - b["claimed_corrected"] == finding["orders"]
    assert client.get("/api/plan?settled=true").json()["ready"] is True


def test_rows_say_what_the_tests_showed(client):
    rows = client.get("/api/plan").json()["rows"]
    assert len(rows) == 12
    assert sum(r["tested"] for r in rows) == 6
    assert any(r["tested"] and not r["shown"] for r in rows)
    assert all(r["why_untested"] for r in rows if not r["tested"])


def test_the_chosen_move_wins_over_the_year_and_costs_cash_now(client):
    p = client.get("/api/plan?settled=true").json()
    d = p["default_move"]
    m = client.get("/api/move", params=d).json()
    assert m["year"]["low"] > 0 and m["cash_gap"] < 0
    assert len(m["now"]) == len(m["after"]) == 12


def test_every_figure_opens_its_sql_and_rows(client):
    for r in client.get("/api/plan").json()["rows"]:
        for figure in ("spent", "claimed", "added", "cost", "payback"):
            res = client.get("/api/figure", params={"row": r["key"], "figure": figure})
            assert res.status_code == 200, (r["key"], figure)
            body = res.json()
            assert "SELECT" in body["sql"]
            if body["why_empty"] is None:
                assert body["rows"], (r["key"], figure)


def test_bad_input_is_refused(client):
    assert client.get("/api/figure?row=Z:x&figure=spent").status_code == 422
    assert client.get("/api/move?frm=B:paid_social&to=C:video&dollars=10").status_code == 409
    assert client.get("/api/move?frm=B:paid_social&to=A:video&dollars=-5").status_code == 422


def test_the_sentence_reads_right_for_a_loss_and_for_no_move(client):
    def move(frm, to, dollars):
        params = {"frm": frm, "to": to, "dollars": dollars, "settled": True}
        return client.get("/api/move", params=params).json()

    loss = move("A:video", "B:paid_social", 45000)["sentence"]
    assert "likely a loss of between $" in loss and "-$" not in loss
    still = move("B:paid_social", "A:video", 0)["sentence"]
    assert "No money is moved yet." in still and "adds" not in still
