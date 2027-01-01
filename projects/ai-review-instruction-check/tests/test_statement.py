import io

import pytest
from docx import Document
from fastapi.testclient import TestClient

from instrcheck import api


@pytest.fixture
def client():
    return TestClient(api.app)


def draw(client, wording):
    return client.post("/api/draw", json={"wording": wording}).json()


def blocks(client, place="us"):
    return client.get(f"/api/statement?place={place}").json()["blocks"]


def text(bl):
    return "\n".join(b.get("text", "") + " ".join(" ".join(r) for r in b.get("rows", []))
                     for b in bl)


def word(client, place="us"):
    res = client.get(f"/api/statement.docx?place={place}")
    doc = Document(io.BytesIO(res.content))
    cells = [c.text for t in doc.tables for row in t.rows for c in row.cells]
    return "\n".join([p.text for p in doc.paragraphs] + cells)


def test_a_stopped_draw_stays_on_the_statement_even_after_a_reset(client):
    draw(client, "first")
    draw(client, "explained")
    assert "Draw 1" in text(blocks(client)) and "Draw 2" in text(blocks(client))
    client.post("/api/reset")
    assert client.get("/api/start").json()["draws"] == []
    draw(client, "explained")
    said = text(blocks(client))
    rows = [r for b in blocks(client) if b["kind"] == "table" for r in b["rows"]]
    assert {"Draw 1", "Draw 2", "Draw 3"} <= {r[0] for r in rows}
    assert "before a reset" in said
    assert "stopped" in said


def test_stopped_statement_has_no_signature_line(client):
    assert draw(client, "first")["stopped"]
    for said in (text(blocks(client)), word(client)):
        assert "Not for signature: stopped" in said
        assert "Signature of" not in said


def test_passing_statement_has_a_signature_line(client):
    result = draw(client, "explained")
    while result["stopped"]:
        result = draw(client, "explained")
    assert "Signature of the attorney" in word(client)


def test_the_place_changes_only_its_paragraph_and_who_signs(client):
    draw(client, "explained")
    us = blocks(client, "us")
    for place in ("ew", "eu"):
        other = blocks(client, place)
        assert len(other) == len(us)
        changed = {b.get("role") for a, b in zip(us, other, strict=True) if a != b}
        assert changed <= {"place", "signer"}
        assert "place" in changed
    assert "incomplete" in text(blocks(client, "eu"))


def test_word_file_figures_equal_the_page(client):
    result = draw(client, "first")
    said = word(client)
    for line in result["lines"]:
        assert line in said
    assert result["answer"] in said


def test_no_statement_before_a_draw(client):
    assert client.get("/api/statement?place=us").status_code == 409


def test_csv_lists_every_drawn_mail(client):
    result = draw(client, "first")
    rows = client.get("/api/sample.csv?draw=1").text.strip().splitlines()
    assert len(rows) == result["size"] + 1


def test_two_visitors_do_not_see_each_other():
    a, b = TestClient(api.app), TestClient(api.app)
    draw(a, "first")
    assert b.get("/api/start").json()["draws"] == []
