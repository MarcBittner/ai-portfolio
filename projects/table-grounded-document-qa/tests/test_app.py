import pytest
from fastapi.testclient import TestClient

from docqa.api import app
from docqa.corpus import make_document


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def ask(client, doc, question):
    r = client.post("/api/ask", json={"document": doc, "question": question})
    assert r.status_code == 200, r.text
    return {a["pipeline"]: a for a in r.json()["answers"]}


def question(client, doc, kind):
    d = next(d for d in client.get("/api/documents").json() if d["id"] == doc)
    return next(q for q in d["questions"] if q["kind"] == kind)


def test_row_on_a_continued_page_is_read_and_cited(client):
    q = question(client, "continued", "row on a later page")
    answers = ask(client, "continued", q["text"])
    assert answers["model"]["correct"] and not answers["flat"]["correct"]
    assert answers["model"]["citations"][0]["page"] == 2


def test_units_caption_scales_money_but_not_headcount(client):
    money = ask(client, "continued", question(client, "continued", "two-cell calculation")["text"])["model"]
    assert money["correct"] and any("x 1,000" in s for s in money["steps"])
    heads = ask(client, "continued", question(client, "continued", "units differ by table")["text"])["model"]
    assert heads["correct"] and not any("x 1,000" in s for s in heads["steps"])


def test_footnote_travels_with_the_value(client):
    a = ask(client, "continued", question(client, "continued", "footnoted cell")["text"])["model"]
    assert a["correct"] and "restated" in a["reason"]


@pytest.mark.parametrize("text", ["What was Q1 revenue at Atlantis, in dollars?", "What was Q3 revenue at Northgate, in dollars?",
                                  "Who signed the report?"])
def test_declines_what_the_document_does_not_say(client, text):
    assert ask(client, "continued", text)["model"]["value"] is None


def test_reworded_row_name_is_a_known_miss(client):
    assert ask(client, "continued", question(client, "continued", "reworded row name")["text"])["model"]["value"] is None


def test_benchmark_is_reported_for_both_sets(client):
    bench = client.get("/api/bench").json()
    for name in ("same", "unseen"):
        kinds = bench[name]["kinds"]
        assert kinds["row on a later page"]["model"] > kinds["row on a later page"]["flat"]
        assert kinds["reworded row name"]["model"] == 0
    assert bench["unseen"]["kinds"]["totals row"]["model"] < bench["unseen"]["kinds"]["totals row"]["n"]


def test_upload_reads_tables_and_answers(client):
    doc = make_document(123)
    r = client.post("/api/documents", files={"file": ("mine.pdf", doc.pdf, "application/pdf")})
    assert r.status_code == 201, r.text
    doc_id = r.json()["id"]
    assert client.get(f"/api/documents/{doc_id}/tables").json()[0]["columns"][0] == "Revenue Q1"
    total = next(q for q in doc.questions if q.kind == "two-cell calculation")
    assert ask(client, doc_id, total.text)["model"]["value"] == total.answer
    assert client.get(f"/api/documents/{doc_id}/pages/1.png").headers["content-type"] == "image/png"


@pytest.mark.parametrize("content,status", [(b"hello", 422), (b"%PDF-1.4 broken", 422), (b"%PDF-" + b"0" * 2_100_000, 413)])
def test_bad_uploads_are_refused(client, content, status):
    assert client.post("/api/documents", files={"file": ("x.pdf", content, "application/pdf")}).status_code == status


def test_pages_and_unknown_ids(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/documents/continued/pages/99.png").status_code == 404
    assert client.get("/api/documents/nope/tables").status_code == 404
    assert "Table-grounded document QA" in client.get("/").text
