import json

import pytest

from connectorproof import engine, propose, sample


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.setattr(propose, "budget", propose.Budget(100))


@pytest.fixture
def docs():
    return tuple(engine.read_export(x) for x in sample.build())


@pytest.fixture
def spec(docs):
    return propose.propose(docs[0])["spec"]


@pytest.fixture
def good(spec):
    return {
        **spec, "key": ["check.id", "repo", "function", "evidence"], "missing": "close_if_scanned", "mask_secrets": True,
        "severity_map": {**spec["severity_map"], "BLOCKER": "critical"},
    }


def row(rule="R1", asset="app", path="a.py", line=10, sev="High", title="t", **more):
    return {"rule": rule, "asset": asset, "path": path, "line": line, "sev": sev, "title": title, **more}


def small(rows, targets=("app",), at="2026-01-01"):
    return json.loads(json.dumps({"at": at, "targets": [{"n": t, "s": "ok"} for t in targets], "rows": rows}))


SMALL = {
    "findings_at": "rows", "fields": {"title": "title", "rule": "rule", "asset": "asset", "severity": "sev", "path": "path", "line": "line", "detail": "note"},
    "severity_map": {"High": "high"}, "key": ["rule", "asset", "path"], "coverage": {"at": "targets", "name": "n", "status": "s", "done": ["ok"]},
    "missing": "close_if_scanned", "mask_secrets": False, "scanned_at": "at",
}
