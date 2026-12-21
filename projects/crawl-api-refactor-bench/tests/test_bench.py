import pytest
from fastapi.testclient import TestClient

from bench import parsers
from bench.api import app
from bench.bench import compare
from bench.pages import corpus


@pytest.mark.parametrize("fn", [parsers.legacy, parsers.fast])
def test_parsers_recover_every_item_on_static_and_script_pages(fn):
    for p in corpus(8):
        want = [{**x, "price": float(x["price"])} for x in p["truth"]]
        assert fn(p["html"]) == want, p["kind"]


def test_corpus_has_both_page_kinds():
    assert {p["kind"] for p in corpus(8)} == {"static", "script"}


def test_compare_reports_identical_output_and_a_cost_per_million():
    r = compare(20)
    assert r["identical_output"]
    assert r["parsers"]["refactored"]["usd_per_million_pages"] > 0
    assert r["parsers"]["legacy"]["pages_correct"] == 20


def test_api_extract_and_bad_input():
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    r = c.get("/api/extract/3", params={"parser": "legacy"}).json()
    assert r["kind"] == "script" and r["count"] == 40 and r["rendering"] == "snapshot"
    assert c.get("/api/extract/3", params={"parser": "x"}).status_code == 400
    assert c.get("/api/extract/99999").status_code == 404
