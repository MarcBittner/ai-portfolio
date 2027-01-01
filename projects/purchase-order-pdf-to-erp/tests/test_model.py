import json

from poerp import model
from poerp.data import INITIAL_STOCK, MAILS
from poerp.pdfgen import make_pdf
from poerp.reader import read
from poerp.rules import evaluate

LINES = [{"item": "NX-100", "qty": "6", "unit": "boxes", "price": "18.40"},
         {"item": "NX-300", "qty": "9", "unit": "boxes", "price": "22.00"}]


def answer(monkeypatch, lines, total="308.40"):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(model, "ask", lambda text: json.loads(json.dumps(
        {"po": "TB-3120", "date": "2026-12-31", "total": total, "lines": lines})))
    return read(make_pdf(MAILS["m8"][1]))


def test_a_model_reading_is_kept_only_where_the_words_are_on_the_page(monkeypatch):
    doc = answer(monkeypatch, LINES)
    assert doc["read_by"] == "model" and doc["lines"][0]["price"]["box"]
    assert evaluate(doc, INITIAL_STOCK, {})["held"] is None


def test_an_invented_value_is_dropped_and_the_line_is_held(monkeypatch):
    invented = [{**LINES[0], "price": "17.00"}, LINES[1]]
    doc = answer(monkeypatch, invented)
    assert doc["lines"][0]["price"] is None
    result = evaluate(doc, INITIAL_STOCK, {})
    assert result["held"] or result["lines"][0]["holds"][0]["rule"] == "unread"


def test_a_failing_model_leaves_the_order_held(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    doc = read(make_pdf({**MAILS["m8"][1], "po": "TB-9999"}))
    assert doc["read_by"] == "rules" and evaluate(doc, INITIAL_STOCK, {})["held"]
