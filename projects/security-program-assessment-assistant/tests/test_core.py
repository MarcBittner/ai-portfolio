import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from spa import api, evaluation, gateway, narrate
from spa.catalog import CONTROLS, FRAMEWORKS, controls_for, validate_frameworks
from spa.plan import assess, check_evidence
from spa.scan import scan

DATA = Path(api.DATA)
INTAKE = json.loads((DATA / "intake.json").read_text())
BUNDLE = (DATA / "bundle.txt").read_text()
client = TestClient(api.app)


def rules(text):
    return {(f.rule, f.resource) for f in scan(text)}


def test_catalog_refs_and_deps_are_consistent():
    for c in CONTROLS.values():
        assert set(c["refs"]) <= set(FRAMEWORKS)
        assert all(d in CONTROLS for d in c["deps"])
    assert len(controls_for(["soc2"])) > 15


def test_unmapped_framework_is_refused():
    with pytest.raises(ValueError, match="not in the catalog"):
        validate_frameworks(["fedramp"])
    with pytest.raises(ValueError):
        validate_frameworks([])


def test_scan_reports_every_seeded_issue_and_no_decoy():
    r = evaluation.scan_eval()
    assert r["recall"] == 1.0 and r["precision"] == 1.0 and not r["decoys_reported"]


def test_scan_holdout():
    r = evaluation.scan_eval("holdout.txt", "holdout")
    assert r["recall"] == 1.0 and r["precision"] == 1.0 and not r["decoys_reported"]


def test_comment_is_not_a_finding():
    tf = '### file: a.tf\nresource "aws_db_instance" "d" {\n  storage_encrypted = true\n  # publicly_accessible = true\n}\n'
    assert not any(f.rule == "rds-public" for f in scan(tf))


def test_finding_carries_reproducible_evidence():
    lines = BUNDLE.split("### file: ")
    files = {chunk.split("\n", 1)[0].strip(): chunk.split("\n", 1)[1] for chunk in lines[1:]}
    for f in scan(BUNDLE):
        if f.resource in ("(account)", "(namespace)"):
            continue
        assert files[f.file].split("\n")[f.line - 1].strip() == f.evidence or f.evidence in files[f.file]


def test_scan_finding_changes_status_to_contradicted():
    a = assess(INTAKE, BUNDLE)
    assert {"ENC-REST", "NET-ADMIN", "K8S-PRIV"} <= set(a["contradictions"])
    assert not assess(INTAKE, "")["contradictions"]


def test_plan_respects_dependencies_and_capacity():
    items = {i["id"]: i for i in assess(INTAKE, BUNDLE)["plan"]["items"]}
    for i in items.values():
        for d in i["deps"]:
            assert items[d]["due"] <= i["start"]
    by_owner = {}
    for i in items.values():
        by_owner.setdefault(i["owner"], []).append((i["start"], i["due"]))
    for spans in by_owner.values():
        spans.sort()
        assert all(b[0] >= a[1] for a, b in zip(spans, spans[1:], strict=False))


def test_riskiest_contradiction_is_scheduled_first():
    first = sorted(assess(INTAKE, BUNDLE)["plan"]["items"], key=lambda i: i["day"])[:4]
    assert {"DATA-PUBLIC", "NET-ADMIN", "NET-PUBDB"} <= {i["id"] for i in first}


def test_evidence_validation():
    assert check_evidence("") and check_evidence("http://a.example.com/x") and check_evidence("https://a b")
    assert check_evidence("https://wiki.example.com/policy") is None


def test_progress_needs_valid_link():
    base = assess(INTAKE, BUNDLE)["frameworks"]["soc2"]["audit_ready"]
    good = assess(INTAKE, BUNDLE, {"IR-PLAN": {"evidence": "https://wiki.example.com/ir"}})
    bad = assess(INTAKE, BUNDLE, {"IR-PLAN": {"evidence": "done, trust me"}})
    assert good["frameworks"]["soc2"]["audit_ready"] > base
    assert bad["frameworks"]["soc2"]["audit_ready"] == base and bad["rejected_evidence"][0]["control"] == "IR-PLAN"
    assert "IR-PLAN" not in {i["id"] for i in good["plan"]["items"]}


def test_narration_check_rejects_invented_numbers_and_ids():
    facts = narrate.summary_facts(assess(INTAKE, BUNDLE))
    nums = narrate.allowed_numbers(facts)
    assert narrate.check(narrate.deterministic_summary(facts), nums)[0]
    assert not narrate.check("You are at 97% and well prepared.", nums)[0]
    assert narrate.check("Two points. 1. Data is exposed. 2. A reviewer would flag it.", set())[0]
    assert not narrate.check("You have 3 problems, 1. data. 2. access.", set())[0]
    assert not narrate.check("Start with ZZZ-FAKE for the best result.", nums)[0]


def test_eval_gate_passes():
    assert evaluation.run()["pass"]


def test_endpoints():
    assert client.get("/health").json()["status"] == "ok"
    assert "Security program assessment assistant" in client.get("/").text
    s = client.get("/api/sample").json()
    r = client.post("/api/assess", json={"intake": s["intake"], "config": s["config"]})
    assert r.status_code == 200 and r.json()["headline"]["contradictions"] >= 8
    bad = client.post("/api/assess", json={"intake": {**s["intake"], "frameworks": ["fedramp"]}})
    assert bad.status_code == 422 and "not in the catalog" in bad.json()["detail"]
    assert client.post("/api/assess", json={"intake": {"frameworks": ["soc2"], "answers": 5}}).status_code == 422
    assert client.get("/api/eval").json()["pass"]


def test_narrate_falls_back_without_gateway(monkeypatch):
    monkeypatch.setattr(gateway, "URL", "")
    s = client.get("/api/sample").json()
    n = client.post("/api/narrate", json={"intake": s["intake"], "config": s["config"], "kind": "summary"}).json()
    assert n["source"] == "deterministic" and "No model used" in n["note"]
    e = client.post("/api/narrate", json={"intake": s["intake"], "config": s["config"], "kind": "explain", "finding": 0}).json()
    assert e["source"] == "deterministic"
    assert client.post("/api/narrate", json={"intake": s["intake"], "config": s["config"], "kind": "explain", "finding": 99}).status_code == 422


def test_narrate_with_model_checked(monkeypatch):
    def fake(system, prompt, visitor="", max_tokens=90):
        return {"text": "You are at 97% and fine.", "tier": "fallback", "label": "small model", "model": "q", "ms": 5}
    monkeypatch.setattr(gateway, "chat", fake)
    s = client.get("/api/sample").json()
    n = client.post("/api/narrate", json={"intake": s["intake"], "config": s["config"], "kind": "summary"}).json()
    assert n["source"] == "deterministic" and n["model"]["verified"] is False and "rejected" in n["note"]
    ok = "Northwind Analytics is partway there, with a few surprises to fix first."
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: {"text": ok, "tier": "fallback", "label": "l", "model": "q", "ms": 5})
    n = client.post("/api/narrate", json={"intake": s["intake"], "config": s["config"], "kind": "summary"}).json()
    assert n["source"] == "model (fallback)" and n["text"] == ok


def test_gateway_retries_a_full_queue(monkeypatch):
    import io
    import json as j
    import urllib.error

    calls = {"n": 0}

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_open(req, timeout=0):
        calls["n"] += 1
        if calls["n"] < 3:
            raise urllib.error.HTTPError("u", 429, "busy", {"Retry-After": "1"}, None)
        return Resp(j.dumps({"choices": [{"message": {"content": "ok text here"}}], "x_tier": "fallback"}).encode())

    monkeypatch.setattr(gateway, "URL", "http://gw")
    monkeypatch.setattr(gateway.urllib.request, "urlopen", fake_open)
    monkeypatch.setattr(gateway.time, "sleep", lambda s: None)
    assert gateway.chat("s", "p")["text"] == "ok text here" and calls["n"] == 3
    monkeypatch.setattr(gateway, "MAX_WAIT", 0)
    calls["n"] = 0
    with pytest.raises(RuntimeError, match="busy"):
        gateway.chat("s", "p")
