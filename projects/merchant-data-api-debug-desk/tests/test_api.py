import json

import pytest
from django.test import Client

K = {"HTTP_X_API_KEY": "demo-key-1234"}


@pytest.fixture(scope="module")
def c():
    return Client()


def test_health(c):
    assert c.get("/health").json() == {"ok": True}


def test_api_requires_key(c):
    assert c.get("/api/v1/transactions").status_code == 401
    assert c.get("/api/v1/export/daily").status_code == 401


def test_keyset_walk_has_no_duplicates_and_one_query(c):
    seen, cur = [], None
    for _ in range(3):
        r = c.get("/api/v1/transactions", {"merchant": 2, "limit": 40, **({"cursor": cur} if cur else {})}, **K)
        assert r.status_code == 200 and r["X-Query-Count"] == "1"
        body = r.json()
        seen += [t["id"] for t in body["data"]]
        cur = body["next_cursor"]
    assert len(seen) == len(set(seen)) == 120


def test_bad_params_rejected(c):
    assert c.get("/api/v1/transactions", {"merchant": 999}, **K).status_code == 400
    assert c.get("/api/v1/transactions", {"cursor": "nonsense"}, **K).status_code == 400


def test_keyset_matches_offset_rows(c):
    r = c.get("/demo/paging", {"merchant": 1, "depth": 5000}).json()
    assert r["offset"]["rows"] == r["keyset"]["rows"] == 50
    assert r["keyset"]["queries"] == r["offset"]["queries"] == 1


def test_n_plus_one_detected_then_fixed(c):
    bad = c.get("/demo/debug", {"scenario": "n_plus_one"}).json()
    assert bad["queries"] >= 50 and bad["findings"][0]["code"] == "n_plus_one"
    good = c.get("/demo/debug", {"scenario": "n_plus_one", "fixed": 1}).json()
    assert good["queries"] == 1 and good["findings"][0]["code"] == "healthy"


def test_missing_index_detected_from_plan_then_fixed(c):
    bad = c.get("/demo/debug", {"scenario": "missing_index"}).json()
    assert bad["index_present"] is False and bad["findings"][0]["code"] == "full_scan"
    good = c.get("/demo/debug", {"scenario": "missing_index", "fixed": 1}).json()
    assert good["index_present"] is True and good["findings"][0]["code"] == "healthy"
    assert good["result"] == bad["result"]


def test_export_streams_ndjson_matching_summary(c):
    r = c.get("/api/v1/export/daily", {"day": "2026-10-01"}, **K)
    rows = [json.loads(x) for x in b"".join(r.streaming_content).decode().splitlines()]
    assert rows and all(t["ts"].startswith("2026-10-01") for t in rows)
    s = c.get("/demo/summary", {"day": "2026-10-01"}).json()
    settled = sum(1 for t in rows if t["status"] == "settled")
    assert sum(b["n"] for b in s["settled_by_brand"]) == settled


def test_export_bad_day(c):
    assert c.get("/api/v1/export/daily", {"day": "x"}, **K).status_code == 400


def test_dropped_index_does_not_leak_into_other_requests(c):
    c.get("/demo/debug", {"scenario": "missing_index", "merchant": 8})
    r = c.get("/demo/paging", {"merchant": 1, "depth": 5000}).json()
    assert "SCAN" not in " ".join(r["offset"]["plan"] + r["keyset"]["plan"])
