import json
import re

from fastapi.testclient import TestClient

from pretax_bench.app import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    page = client.get("/")
    assert page.status_code == 200 and "Sort the 80 products" in page.text


def test_the_two_switches_pick_the_way():
    pick = {(0, 0): "short", (1, 0): "found", (1, 1): "cascade"}
    for (rules_on, larger), way in pick.items():
        assert client.get(f"/api/sort?rules={rules_on}&larger={larger}").json()["way"] == way


def test_the_larger_model_switch_needs_the_rule_text():
    reply = client.get("/api/sort?rules=0&larger=1")
    assert reply.status_code == 422 and "rule text" in reply.json()["detail"]


def test_a_product_shows_its_text_the_rule_and_each_answer():
    detail = client.get("/api/product/1").json()
    assert detail["text"] and detail["rules"][0]["url"].startswith("https://www.irs.gov/")
    assert len(detail["answers"]) == 4
    assert client.get("/api/product/81").status_code == 404
    assert client.get("/api/product/0").status_code == 404


def test_no_internal_id_or_empty_value_reaches_the_reader():
    replies = [client.get(f"/api/sort?rules={r}&larger={g}").json() for r, g in ((0, 0), (1, 0), (1, 1))]
    replies += [client.get(f"/api/product/{n}").json() for n in range(1, 81)]
    text = json.dumps(replies)
    assert "null" not in text
    assert not re.search(r"\b(faq-\d+|p502-[a-z]|p969-|alert-note|g\d\d)\b", text)
