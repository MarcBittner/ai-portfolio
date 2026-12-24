import json

import pytest
from fastapi.testclient import TestClient

from workjudge import harness, judge, ledger
from workjudge.api import app

client = TestClient(app)


def verdict(code):
    return judge.judge(code)["verdict"]


def failed(rep):
    return {c["name"].split(":")[0] for c in rep["checks"] if not c["passed"]}


def test_clean_code_is_approved():
    assert verdict(harness.CLEAN) == "approved"


def test_float_rounding_fails_financial_reference():
    rep = judge.judge(harness.FLOAT)
    assert rep["verdict"] == "rejected"
    assert any(c["category"] == "financial" and not c["passed"] and "2026-04 revenue" in c["detail"] for c in rep["checks"])


def test_quadratic_rollup_fails_only_performance():
    rep = judge.judge(harness.SLOW)
    assert rep["verdict"] == "rejected"
    assert {c["category"] for c in rep["checks"] if not c["passed"]} == {"performance"}


def test_tenant_leak_is_blocked():
    rep = judge.judge(harness.LEAK)
    assert rep["verdict"] == "blocked"
    assert any("tenant isolation" in c["name"] and not c["passed"] for c in rep["checks"])


def test_outside_access_is_blocked_without_running():
    rep = judge.judge(harness.OUTSIDE)
    assert rep["verdict"] == "blocked" and rep["executed"] is False


@pytest.mark.parametrize("code", ["x = ().__class__", "def build_pnl(entries, tenant):\n    return eval('1')", "import subprocess"])
def test_escape_attempts_do_not_execute(code):
    rep = judge.judge(code)
    assert rep["verdict"] == "blocked" and rep["executed"] is False


def test_reference_matches_clean_on_fixture():
    fx = ledger.reference_fixture()
    ns = {}
    exec(harness.CLEAN, ns)
    assert ns["build_pnl"](fx, "acme") == ledger.reference_pnl(fx, "acme")


def test_scenarios_end_as_designed():
    got = {s["id"]: harness.run_scenario(s["id"]) for s in harness.SCENARIOS}
    assert [len(got[i]["steps"]) for i in ("clean", "rounding", "slow", "leak", "outside", "protected", "stuck")] == [1, 2, 2, 1, 1, 1, 3]
    assert got["rounding"]["steps"][-1]["judge"]["verdict"] == "approved"
    assert got["leak"]["escalated_to"] == "Security on-call"
    assert got["protected"]["steps"][0]["judge"]["verdict"] == "escalate"
    assert got["stuck"]["escalated_to"] == "Ledger owner"
    assert got["outside"]["steps"][0]["tool_calls"][0]["decision"] == "denied"


def test_ingest_is_idempotent_and_incremental_equals_full_recompute():
    client.post("/api/ledger/reset")
    first = client.post("/api/ledger/ingest", json={"batch": 1}).json()
    assert first["added"] == 50
    again = client.post("/api/ledger/ingest", json={"batch": 1}).json()
    assert again["added"] == 0 and again["duplicates_skipped"] == 50
    client.post("/api/ledger/ingest", json={"batch": 2})
    assert client.get("/api/ledger/reconcile").json()["matches"] is True
    assert client.get("/api/ledger/pnl", params={"tenant": "acme"}).json()


def test_same_id_with_different_amount_is_rejected_not_applied():
    client.post("/api/ledger/reset")
    row = {"id": "x1", "tenant": "t", "period": "2026-01", "account": "4000", "amount": "10.00"}
    client.post("/api/ledger/ingest", json={"entries": [row]})
    r = client.post("/api/ledger/ingest", json={"entries": [{**row, "amount": "99.00"}]}).json()
    assert r["conflicts_rejected"] == 1
    assert client.get("/api/ledger/pnl", params={"tenant": "t"}).json()["2026-01"]["revenue"] == "10.00"


def test_pages_and_api():
    assert client.get("/health").json()["ok"] is True
    assert "Agent work judge" in client.get("/").text
    assert client.post("/api/run/nope").status_code == 404
    assert client.post("/api/judge", json={"code": harness.CLEAN}).json()["verdict"] == "approved"


ESCAPE = """
import collections

def build_pnl(entries, tenant):
    m = collections._sys.modules
    {line}
    return {{}}
"""


@pytest.mark.parametrize("line", [
    'm["posix"].listdir("/")',
    'm["posix"].open("/etc/passwd", 0)',
    'm["posix"].open("/tmp/x", 577)',
    'm["posix"].fork()',
    'm["posix"].execv("/bin/sh", ["sh"])',
    'm["posix"].posix_spawn("/bin/true", ["true"], {})',
    'm["posix"].kill(1, 0)',
    'm["_ctypes"].dlopen(None, 0) and m["ctypes"].CDLL(None).socket(2, 1, 0) < 0 and m["posix"].stat("/")',
])
def test_code_that_leaves_the_filter_reaches_nothing(line):
    got = judge.run_sandbox(ESCAPE.format(line=line), [{"name": "a", "entries": [], "tenant": "t"}])
    assert got["cases"]["a"]["error"].startswith("PermissionError")


def test_nothing_runs_where_the_lock_cannot_be_set(monkeypatch, tmp_path):
    broken = tmp_path / "runner.py"
    broken.write_text(judge.RUNNER.read_text().replace('sys.platform != "linux"', "True"))
    monkeypatch.setattr(judge, "RUNNER", broken)
    assert "not run" in judge.run_sandbox(harness.CLEAN, [])["load_error"]


def answer(body):
    line = f"import collections\n\ndef build_pnl(entries, tenant):\n    p = collections._sys.modules['posix']\n    {body}\n    return {{}}\n"
    return judge.judge(line)


@pytest.mark.parametrize("body, says", [
    ("[p.write(1, b'x' * 100000) for _ in range(1000)]", "more than 1 MB"),
    ("[p.write(2, b'x' * 100000) for _ in range(1000)]", "more than 1 MB"),
    ("p.write(1, b'garbage'); p._exit(0)", "could not be read"),
    ("p.write(1, b'{}'); p._exit(0)", "could not be read"),
    ("p.write(1, b'\\xff\\xfe'); p._exit(0)", "could not be read"),
    ("p.write(1, b'[' * 200000); p._exit(0)", "could not be read"),
    ("p.write(1, b'{\"cases\": {\"empty\": 1}}'); p._exit(0)", "could not be read"),
    ("p._exit(3)", "killed by resource limit"),
    ("p.abort()", "killed by resource limit"),
])
def test_a_spoiled_answer_is_a_rejection(body, says):
    got = answer(body)
    assert got["verdict"] == "rejected" and says in got["checks"][-1]["detail"]


def test_printing_does_not_spoil_an_honest_submission():
    got = judge.run_sandbox("def build_pnl(entries, tenant):\n    print('hi')\n    return {}\n", [{"name": "a", "entries": [], "tenant": "t"}])
    assert got["cases"]["a"]["result"] == {}


@pytest.mark.parametrize("value", ["None", "[]", "{'2026-01': 5}", "{'2026-01': None}", "'x' * 100000"])
def test_a_wrong_shape_is_rejected_with_a_short_reason(value):
    got = judge.judge(f"def build_pnl(entries, tenant):\n    return {value}\n")
    assert got["verdict"] in ("rejected", "blocked") and len(json.dumps(got)) < 6000
    assert not next(c for c in got["checks"] if c["name"].startswith("empty ledger"))["passed"]


@pytest.mark.parametrize("code", ["-" * 7900, "a" + ".b" * 3900, "x = '\ud800'", "(" * 3000])
def test_text_the_parser_cannot_take_is_a_rejection(code):
    assert verdict(code) == "rejected"


def test_a_full_house_answers_at_once():
    held = [judge.SLOTS.acquire(blocking=False) for _ in range(2)]
    try:
        assert held == [True, True] and verdict(harness.CLEAN) == "busy"
    finally:
        judge.SLOTS.release(2)
