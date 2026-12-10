import base64
import json
import os
import shutil
from pathlib import Path

import pytest

from quotegate import advise
from quotegate.changes import BY_ID, CHANGES
from quotegate.stack import jwt
from quotegate.verdict import compare, percentile, verdict


def result(**kw):
    base = {"status": 200, "rows": 2, "ids": [1, 2], "keys": ["id", "address"],
            "foreign_rows": 0, "by_id": {}, "error": "", "p50": 2.0, "p99": 4.0}
    return {**base, **kw}


def kinds(after, before=None):
    return [f["kind"] for f in compare(before or result(), after)]


def test_unchanged_request_has_no_findings():
    assert kinds(result()) == []


def test_foreign_rows_are_an_access_finding():
    assert kinds(result(foreign_rows=3, ids=[7, 8])) == ["access"]


def test_refused_caller_reading_rows_is_access():
    assert kinds(result(), result(status=401, rows=0, ids=[], keys=[])) == ["access"]


def test_error_missing_field_and_changed_rows_are_breaking():
    assert kinds(result(status=400, error="no column")) == ["breaking"]
    assert kinds(result(keys=["id"])) == ["breaking"]
    assert kinds(result(ids=[1], rows=1)) == ["breaking"]


def test_changed_values_are_a_data_finding():
    before = result(by_id={1: {"id": 1, "premium": 1480.5}, 2: {"id": 2, "premium": 900.0}})
    after = result(by_id={1: {"id": 1, "premium": 1479.0}, 2: {"id": 2, "premium": 900.0}})
    found = compare(before, after)
    assert [f["kind"] for f in found] == ["data"]
    assert "1 of 2 rows" in found[0]["detail"] and "1480.5 → 1479.0" in found[0]["detail"]
    assert compare(before, before) == []


def test_latency_rule():
    assert kinds(result(p50=8.0, p99=6.0)) == ["latency"]
    assert kinds(result(p50=3.4, p99=30.0)) == ["latency"]
    assert kinds(result(p50=2.1, p99=30.0)) == []
    assert kinds(result(p50=3.0, p99=6.0)) == []


def test_verdict_ranks_access_first():
    assert verdict([{"kind": "latency"}, {"kind": "access"}]) == "access"
    assert verdict([]) == "pass"


def test_percentile_nearest_rank():
    assert percentile([float(i) for i in range(1, 101)], 0.99) == 99.0
    assert percentile([5.0], 0.5) == 5.0


def test_parse_model_reply():
    out = advise.parse("**CAUSE:** no index.\nFIX: ```sql\nCREATE INDEX i ON quotes (agency_id);\n"
                       "DROP TABLE quotes;\n```\nNOTE: slow inbox. add it back.")
    assert out["cause"] == "no index."
    assert out["fix"] == "CREATE INDEX i ON quotes (agency_id)"


@pytest.mark.parametrize("fix", [c.rule_fix for c in CHANGES if c.rule_fix])
def test_rule_fixes_are_runnable(fix):
    assert advise.runnable(fix) == ""


@pytest.mark.parametrize("fix", [
    "", "DROP TABLE quotes", "GRANT SELECT ON quotes TO anon",
    "ALTER VIEW quote_report OWNER TO postgres",
    "ALTER TABLE quotes DISABLE ROW LEVEL SECURITY",
    "ALTER POLICY own_quotes ON quotes USING (pg_sleep(9) is null)",
    "CREATE INDEX i ON quotes (id) -- x",
])
def test_other_statements_are_refused(fix):
    assert advise.runnable(fix)


def test_prompt_ignores_timings_so_it_caches():
    def gate(ms):
        return {"findings": [{"kind": "latency", "request": "inbox", "detail": f"{ms} ms"}]}

    change = BY_ID["drop-index"]
    assert advise.prompt(change, gate(1)) == advise.prompt(change, gate(9))


def test_jwt_carries_role_and_org():
    token = jwt("s" * 32, {"role": "agent", "agency_id": 2})
    body = token.split(".")[1]
    assert json.loads(base64.urlsafe_b64decode(body + "=="))["agency_id"] == 2


def test_ask_without_gateway_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = advise.ask(BY_ID["drop-index"], {"findings": []}, "")
    assert out["available"] is False and out["fix"] == ""


HAS_STACK = shutil.which("postgrest") and (
    Path(os.environ.get("PG_BIN", "/usr/lib/postgresql/17/bin")) / "initdb").exists()


@pytest.mark.skipif(not HAS_STACK, reason="needs Postgres and PostgREST (present in the image)")
def test_every_labelled_change_end_to_end():
    from quotegate.evaluate import evaluate
    from quotegate.gate import Gate
    from quotegate.stack import Stack

    stack = Stack()
    stack.start()
    try:
        report = evaluate(Gate(stack))
        assert report["ok"], report
        stack.reset()
        assert Gate(stack).run(BY_ID["add-column"])["verdict"] == "pass"
    finally:
        stack.stop()
