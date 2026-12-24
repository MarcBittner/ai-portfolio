import inspect
import json
from copy import deepcopy

import httpx
import pytest
from fastapi.testclient import TestClient

from switchoff import main, question
from switchoff.main import app

web = TestClient(app)
SAMPLE = web.get("/api/sample").json()


def body(files=None, **terms):
    b = deepcopy(SAMPLE)
    b["files"] |= files or {}
    b["terms"] |= terms
    return b


def plan(**kw):
    r = web.post("/api/plan", json=body(**kw))
    assert r.status_code == 200, r.text
    return r.json()


def test_health():
    assert web.get("/health").json() == {"ok": True}


def test_the_sample_shows_the_problem():
    p = plan()
    assert p["total"]["in_time"] and not p["everything"]["in_time"]
    assert (p["total"]["tables"], p["everything"]["tables"]) == (34, 46)
    assert p["total"]["off"] == "2027-05-31" and p["everything"]["off"] == "2027-06-17"
    assert p["unlisted"] == [] and p["empty_months"] == []


def test_one_owner_can_make_it_late_and_one_more_engineer_brings_it_back():
    late = plan(owners={"mart.web_funnel": "keep"})
    assert not late["total"]["in_time"] and late["total"]["off"] == "2027-06-04"
    assert {"stg.web_events", "dw.fact_web"} <= {t["name"] for t in late["tables"] if t["fate"]["move"]}
    assert late["engineers_needed"] == 3 and plan(owners={"mart.web_funnel": "keep"}, engineers=3)["total"]["in_time"]


def test_three_months_of_log_miss_the_year_end():
    p = plan(months=3)
    assert p["log_short"] and set(p["lost"]) == {"mart.year_end_accruals", "mart.tax_pack", "dw.fact_counts", "stg.counts"}


def test_the_monitor_alone_moves_nothing():
    t = next(t for t in plan()["tables"] if t["name"] == "dw.stock_snapshot_daily")
    assert not t["fate"]["move"] and [d["who"] for d in t["log"]] == ["Row count monitor"]


def test_answers_are_not_stored():
    for r in (web.get("/health"), web.get("/api/sample"), web.post("/api/plan", json=body())):
        assert r.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("terms, says", [
    ({"engineers": 0}, "engineers"), ({"start": "soon"}, "start"), ({"license": -1}, "license"), ({"owners": {"a": "maybe"}}, "keep")])
def test_wrong_terms_are_named(terms, says):
    r = web.post("/api/plan", json=body(**terms))
    assert r.status_code == 422 and says in r.json()["problems"][0]


def test_a_broken_file_answers_with_the_line():
    r = web.post("/api/plan", json=body(files={"tables": "table,size_gb,area\ndw.a,huge,X\n"}))
    assert r.status_code == 422 and r.json()["problems"] == ["Tables, line 2: size_gb must be a number"]


def test_a_plan_past_the_calendar_is_refused():
    rows = "\n".join(f"dw.t{i},999999999,X" for i in range(50))
    r = web.post("/api/plan", json=body(files={"tables": f"table,size_gb,area\n{rows}\n"}))
    assert r.status_code == 422 and "calendar" in r.json()["problems"][0]


def ask(table="dw.stock_snapshot_daily", **terms):
    return web.post("/api/question", json=body(**terms) | {"table": table})


def test_no_question_about_a_table_that_moves():
    assert ask("dw.fact_sales").status_code == 409
    assert ask("dw.nothing").status_code == 422


def test_without_a_model_a_rule_writes_the_sentence(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = ask().json()
    assert d["source"] == "rule" and not d["asked"]
    assert d["holds"] == "Each row holds snapshot day, branch id, product id and qty on hand."
    assert "May 31, 2027" in d["text"] and "November 2025 to December 2026" in d["text"] and "Pricing analysts" in d["text"]


def test_the_letter_does_not_hide_a_reader():
    nobody = "no report or person reads it"
    stopped = ask("mart.rebate_claims", stopped=["Rebate claims app"]).json()["text"]
    assert nobody not in stopped and "Rebate claims app needs it today" in stopped
    short = ask("mart.tax_pack", months=3).json()["text"]
    assert "Earlier months of the log show that Finance close needs it" in short
    assert nobody in ask().json()["text"]


def test_the_letter_says_when_another_owner_has_a_say():
    text = ask("mart.supplier_score", stopped=["Supplier review", "Rebate claims app", "Finance close"]).json()["text"]
    assert "dw.fact_purchases" in text and "also fill other tables" in text and "no other use" not in text


def test_health_answers_while_all_workers_wait():
    assert inspect.iscoroutinefunction(main.health)


def test_the_rule_passes_the_checks_made_for_the_model():
    p = web.post("/api/plan", json=body()).json()
    text = {j["name"]: j["text"] for j in p["jobs"]}
    for t in p["waiting"]:
        makers = next(x["makers"] for x in p["tables"] if x["name"] == t)
        if makers:
            assert question.check(ask(t).json()["holds"], t, "\n".join(text[m] for m in makers)) == []


def answer(monkeypatch, content, **more):
    def post(url, **_):
        return httpx.Response(200, request=httpx.Request("POST", url), content=content if isinstance(content, bytes) else json.dumps(
            {"choices": [{"message": {"content": content}}], **more}))
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://model")
    monkeypatch.setattr(httpx, "post", post)


def test_a_good_sentence_is_used(monkeypatch):
    answer(monkeypatch, "One row is the stock on hand of one product in one branch at the end of one day.")
    d = ask().json()
    assert d["source"] == "model" and "one product in one branch" in d["text"]


@pytest.mark.parametrize("text, why", [
    ("It copies dw.fact_orders each night.", "dw.fact_orders"),
    ("It holds the warehouse_zone of each product.", "warehouse_zone"),
    ("It keeps 365 days of stock.", "365"),
    ("Stock per day. Nobody uses it.", "Nobody"),
    ("Stock per day, safe to delete.", "safe"),
    ("word " * 60, "longer"),
    ("", "empty"),
    ("See https://example.com for stock.", "link")])
def test_a_wrong_sentence_is_refused(monkeypatch, text, why):
    answer(monkeypatch, text)
    d = ask().json()
    assert d["source"] == "rejected" and any(why in w for w in d["wrong"])
    assert d["holds"].startswith("Each row holds snapshot day")


@pytest.mark.parametrize("raw", [b"", b"[]", b"{}", b'{"choices": []}', b'{"choices": [{"message": {"content": null}}]}', b"<html>"])
def test_a_broken_model_answer_falls_back(monkeypatch, raw):
    answer(monkeypatch, raw)
    assert ask().json()["source"] == "rule"


def test_an_offline_gateway_counts_as_no_model(monkeypatch):
    answer(monkeypatch, "One row per day.", x_tier="offline")
    assert ask().json()["source"] == "rule"


def test_a_dead_or_misspelt_address_falls_back(monkeypatch):
    for url in ("http://127.0.0.1:9", "not an address", "http://[bad"):
        monkeypatch.setenv("LLM_GATEWAY_URL", url)
        d = ask().json()
        assert d["source"] == "rule" and d["asked"]


def test_a_body_too_large_is_refused_before_it_is_read():
    whole = web.post("/api/plan", content=b"a" * 4_500_000)
    pieces = web.post("/api/plan", content=(b"a" * 1_000_000 for _ in range(5)))
    for r in (whole, pieces):
        assert r.status_code == 413 and r.json()["problems"] and r.headers["cache-control"] == "no-store"


def test_a_second_plan_waits_and_then_says_busy(monkeypatch):
    monkeypatch.setattr(main, "WAIT", 0.05)
    with main.one_at_a_time():
        r = web.post("/api/plan", json=body())
        assert r.status_code == 503 and "try again" in r.json()["problems"][0]
    assert web.post("/api/plan", json=body()).status_code == 200


def test_the_bytes_of_all_visitors_are_capped_and_given_back(monkeypatch):
    monkeypatch.setattr(main, "MAX_HELD", 1000)
    for _ in range(3):
        assert web.post("/api/plan", json=body()).status_code == 503
    monkeypatch.undo()
    assert web.post("/api/plan", json=body()).status_code == 200
