import json
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from loaddesk import sample
from loaddesk.main import app

client = TestClient(app)
SAMPLE = {"runbook": sample.RUNBOOK, "run": sample.RUN, "rows": sample.ROWS, "now": sample.NOW, "workers": 2}


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Nightly Load Recovery Desk" in client.get("/").text


def test_plan_of_the_sample():
    body = client.post("/api/plan", json=SAMPLE).json()
    assert len(body["steps"]) == 7
    assert body["note"].startswith("# nightly_load")


@pytest.mark.parametrize("change,where", [
    ({"runbook": ""}, "runbook"), ({"run": "{}"}, "run"), ({"rows": "x"}, "rows"), ({"now": "soon"}, "now"),
    ({"now": "2026-13-40T06:40"}, "now"), ({"workers": 0}, "workers"), ({"accept": ["nobody"]}, "accept"),
])
def test_wrong_input_gets_a_sentence_and_the_field(change, where):
    r = client.post("/api/plan", json=SAMPLE | change)
    assert r.status_code == 422
    assert r.json()["where"] == where and len(r.json()["error"]) > 10


def test_too_large_is_refused():
    assert client.post("/api/plan", json=SAMPLE | {"rows": "x" * 2_000_000}).status_code == 413


def test_the_largest_runbook_is_planned_within_five_seconds():
    n = 110
    tasks = {f"t{i}": {"needs": [f"t{i - 10}"] if i >= 10 else [], "writes": "replace", "table": "m.t",
                       "minutes": 1 + i % 7, "owner": "x"} for i in range(n)}
    tasks |= {f"r{i}": {"needs": [f"t{n - 10 + i}"], "refresh_at": f"07:{i:02d}", "readers": i + 1} for i in range(10)}
    book = json.dumps({"timezone": "UTC", "run_date": "2026-03-17", "tasks": tasks})
    run = json.dumps([{"task_id": f"t{i}", "state": "failed"} for i in range(n)])
    start = time.perf_counter()
    r = client.post("/api/plan", json=SAMPLE | {"runbook": book, "run": run, "rows": ""})
    assert r.status_code == 200
    assert time.perf_counter() - start < 5


def test_eight_visitors_at_once_get_their_own_answer():
    def go(i):
        body = {"strategy": "plan" if i % 2 else "all", "now": sample.NOW, "workers": 2, "set_aside": True}
        return i, client.post("/api/run", json=body).json()

    with ThreadPoolExecutor(8) as pool:
        for i, r in pool.map(go, range(8)):
            assert r["doubled_rows"] == (0 if i % 2 else 2392)
