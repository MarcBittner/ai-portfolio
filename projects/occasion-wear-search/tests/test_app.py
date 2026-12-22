import pytest
from fastapi.testclient import TestClient

from outfitsearch import evaluate, stylist
from outfitsearch.api import app, index
from outfitsearch.catalog import JUDGED, SHOPPERS, load_items
from outfitsearch.intent import parse
from outfitsearch.search import BM25, Settings

client = TestClient(app)


def titles(**body):
    return [r["title"] for r in client.post("/api/search", json=body).json()["results"]]


def test_catalog_is_consistent():
    items = load_items()
    ids = {i.id for i in items}
    assert len(ids) == len(items)
    assert all(set(s["history"]) <= ids for s in SHOPPERS.values())
    for _, category, labels in JUDGED:
        assert any(evaluate.grade(i, category, labels, None) == 2 for i in items), (category, labels)


def test_labels_are_not_searchable():
    dress = load_items()[0]
    assert "labels" not in dress.text and "vacation" in dress.labels and "vacation" not in dress.text


def test_query_becomes_filters():
    intent = parse("quiet luxury blazer under $700", ["no heels", "in black"])
    assert (intent.category, intent.max_price, intent.color, intent.excluded) == ("blazer", 700, "black", ["heels"])


def test_cheaper_uses_the_prices_on_screen():
    first = parse("dress", ["cheaper"], [100, 200, 300, 400])
    assert first.max_price == 200
    later = parse("dress", [*first.followups, "no lace"], [50, 60])
    assert later.max_price == 200


def test_bm25_prefers_the_document_with_the_words():
    scores = BM25(["silk slip for the beach", "wool coat"]).scores("beach slip")
    assert scores[0] > scores[1] == 0


def test_filters_hold_in_results():
    data = client.post("/api/search", json={"query": "dress under $150", "followups": ["not black"]}).json()
    assert data["results"]
    assert all(r["price"] <= 150 and r["color"] != "black" and r["category"] == "dress" for r in data["results"])


def test_shopper_taste_changes_the_order():
    query = "a romantic dress for a beach wedding in Ibiza"
    assert titles(query=query, shopper="ines", taste=1) != titles(query=query, shopper="dee", taste=1)


def test_store_boost_lifts_that_store():
    catalog = index()
    def count(boost):
        found = catalog.search(parse("black tie gown"), Settings(boost=boost), [])
        return sum(r["store"] == "Marigold Market" for r in found)

    assert count(1.0) > count(0.0)


def test_complete_the_look_adds_other_categories():
    data = client.post("/api/search", json={"query": "beach wedding dress"}).json()
    assert {r["category"] for r in data["look"]} == {"shoes", "bag", "jewelry"}


def test_gate_passes_baseline_and_refuses_a_heavy_boost():
    base = client.post("/api/evaluate", json={}).json()
    assert base["passed"] and base["change"] == 0
    heavy = client.post("/api/evaluate", json={"boost": 1.0}).json()
    assert not heavy["passed"] and heavy["change"] < -evaluate.MAX_RELEVANCE_DROP


ROWS = [{"title": "Cala Halter Gown", "brand": "Isola", "price": 320, "description": "x"}]


@pytest.mark.parametrize("text,ok", [
    ("Wear the Cala Halter Gown at $320.", True),
    ("Wear the Cala Halter Gown at $99.", False),
    ("Wear the Cala Halter Gown with the Sequin Mini.", False),
    ("Wear something nice.", False),
])
def test_stylist_note_is_checked(text, ok):
    out = stylist.note("gown", ROWS, ["Cala Halter Gown", "Sequin Mini"], chat=lambda _: (text, "test model"))
    assert (out["rejected"] == []) is ok
    assert (out["text"] == text) is ok


def test_stylist_note_without_a_model():
    def down(_):
        raise OSError("down")

    assert "Cala Halter Gown" in stylist.note("gown", ROWS, [], chat=down)["text"]


def test_page_and_health():
    assert client.get("/health").json()["status"] == "ok"
    assert "Describe the look" in client.get("/").text
