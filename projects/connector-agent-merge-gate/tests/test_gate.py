from fastapi.testclient import TestClient

from gate import engine
from gate.api import app

client = TestClient(app)


def test_first_revisions_are_judged_by_running_them():
    b = engine.board()
    assert b["totals"]["merge"] == 2
    failed = {r["id"]: r["failed"] for r in b["changes"] if r["failed"]}
    assert failed == {"CH-102": ["contract"], "CH-103": ["contract"], "CH-104": ["security"], "CH-105": ["security"], "CH-106": ["cost"], "CH-107": ["contract"], "CH-109": ["tests"]}
    assert b["totals"]["escaped"] == []


def test_agent_tests_alone_let_bad_spend_through():
    t = engine.board(gates=("tests",))["totals"]
    assert t["merge"] == 8
    assert {"CH-102", "CH-103", "CH-107"} <= set(t["escaped"])
    assert t["escaped_usd"] > 1000


def test_every_fix_passes_every_gate():
    fixed = tuple(c["id"] for c in engine.CHANGES)
    b = engine.board(fixed=fixed)
    assert b["totals"]["blocked"] == 0 and b["focus"] == []


def test_scan_catches_eval_and_ignores_clean_code():
    assert engine.scan("eval(x)")
    assert engine.scan("def f(r):\n    return r['spend']\n") == []


def test_api():
    assert client.get("/health").json() == {"ok": True}
    assert "merge gate" in client.get("/").text.lower()
    assert client.get("/api/board?gates=").json()["totals"]["merge"] == 9
    d = client.get("/api/changes/CH-102?rev=2").json()
    assert d["verdict"] == "merge" and "+        latest[(r" in d["diff"]
    assert client.get("/api/changes/CH-101?rev=2").status_code == 404
    assert client.get("/api/changes/nope").status_code == 404
