import csv
import io
from concurrent.futures import ThreadPoolExecutor

import pytest
from build import make
from fastapi.testclient import TestClient

from guardforce.main import app

client = TestClient(app)


@pytest.fixture
def case():
    return client.get("/api/sample").json()["case"]


def test_health_and_sample(case):
    assert client.get("/health").status_code == 200
    assert client.post("/api/review", json={"case": case}).json()["money"]["pay_now"] == 2032080


def test_two_visitors_do_not_see_each_other(case):
    action = {"kind": "no_proof", "line": "9999", "reference": "x"}
    lines = [f["line"] for f in client.post("/api/review", json={"case": case}).json()["findings"] if f["kind"] == "hold"]

    def visit(n):
        if n % 2:
            a = {**action, "line": lines[0]}
            return client.post("/api/decide", json={"case": case, "action": a}).json()["review"]["money"]["held"]
        return client.post("/api/review", json={"case": case}).json()["money"]["held"]

    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(visit, range(16)))
    assert set(got[::2]) == {47800} and 47800 not in got[1::2]


def test_a_decision_cannot_be_taken_twice_or_without_a_reason(case):
    line = next(f["line"] for f in client.post("/api/review", json={"case": case}).json()["findings"]
                if f["reason"] == "overtime")
    a = {"kind": "approve", "line": line, "reference": ""}
    assert client.post("/api/decide", json={"case": case, "action": a}).status_code == 409
    a["reference"] = "OT-9"
    r = client.post("/api/decide", json={"case": case, "action": a}).json()
    assert r["change"]["pay_now"] == 15200
    assert client.post("/api/decide", json={"case": r["case"], "action": a}).status_code == 409


def test_bad_input_is_refused_with_the_row(case):
    case["tables"]["invoice"] += "x,1,LOBBY,soon,later,8,REG,38,304\n"
    r = client.post("/api/review", json={"case": case})
    assert r.status_code == 422 and r.json()["problems"][0]["row"] == 69
    for body in (b"{", b"[]", b'{"case": 3}', b'{"case": {"tables": [], "terms": 1}}', b"[" * 50_000,
                 b'{"case": {"tables": {"posts": 5}}}'):
        assert client.post("/api/review", content=body).status_code == 422
    assert client.post("/api/review", content=b" " * 1_100_000).status_code == 413


def test_the_decision_file_adds_up_and_is_safe_to_open(case):
    rows = list(csv.DictReader(io.StringIO(client.post("/api/decision.csv", json={"case": case}).text)))
    assert rows[-1]["line"] == "PAY NOW" and rows[-1]["payable"] == "20320.80"
    assert sum(float(r["payable"]) for r in rows[:-1]) == pytest.approx(20320.80)
    bad = make(invoice=["=1+1,@x,G,2026-12-08 22:00,2026-12-09 06:00,8,REG,60,480"])
    assert "\n'=1+1,'@x" in client.post("/api/decision.csv", json={"case": bad}).text


def test_a_case_built_to_be_slow_is_refused():
    rows = [f"{n},{n},G,2026-12-08 {n // 60:02d}:{n % 60:02d},2026-12-10 {n // 60:02d}:{n % 60:02d},8,REG,60,480"
            for n in range(1000)]
    r = client.post("/api/review", json={"case": make(invoice=rows)})
    assert r.status_code == 422 and "too many" in r.json()["problems"][0]["message"]
