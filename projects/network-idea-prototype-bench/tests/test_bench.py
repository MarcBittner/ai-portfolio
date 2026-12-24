import sys
import types

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from protobench import checks, codegen, draft, engine, llm
from protobench.api import app
from protobench.spec import Spec

client = TestClient(app)


def fact(cid):
    return next(f for f in engine.facts() if f["id"] == cid)


def test_two_fibres_in_one_conduit_are_still_one_point_of_failure():
    assert fact("CKT-201")["cut_that_isolates"] == "L-201"
    assert fact("CKT-202")["has_single_point"] is False


def test_latency_follows_the_shortest_path():
    assert fact("CKT-302")["cloud_latency_ms"] == round(0.6 + 0.0098 * 60, 2)


@pytest.mark.parametrize("sample", checks.SAMPLES, ids=lambda s: s["key"])
def test_rules_draft_passes_the_hand_written_checks(sample):
    result = checks.run(draft.by_rules(sample["need"]), sample["examples"])
    assert result["ready"], result["checks"]


def test_a_wrong_threshold_fails_a_check():
    sample = checks.SAMPLES[0]
    wrong = draft.by_rules(sample["need"].replace("8 hour", "100 hour"))
    result = checks.run(wrong, sample["examples"])
    assert not result["ready"] and "fail" in result["blocked_because"]


@pytest.mark.parametrize("bad", [
    {"field": "customer", "op": "eq", "value": "x"},
    {"field": "encrypted", "op": "eq", "value": "no"},
    {"field": "segment", "op": "eq", "value": "__import__"},
    {"field": "free_gbps", "op": "gt", "value": "1; drop"},
])
def test_the_allow_list_rejects(bad):
    with pytest.raises(ValidationError):
        Spec(title="bad one", filters=[bad])


def test_rejected_model_draft_falls_back_to_rules(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": '{"code": "rm"}', "tier": "t", "model": "m", "label": ""})
    out = draft.draft("Which government circuits are not encrypted?")
    assert out["drafted_by"] == "built-in rules" and "rejected" in out["note"]


def test_generated_test_runs_green_against_generated_endpoint():
    sample = checks.SAMPLES[1]
    files = codegen.files(draft.by_rules(sample["need"]), sample["examples"])
    module = types.ModuleType("prototype")
    exec(compile(files["prototype.py"], "prototype.py", "exec"), module.__dict__)  # noqa: S102
    sys.modules["prototype"] = module
    scope: dict = {}
    exec(compile(files["test_prototype.py"], "test_prototype.py", "exec"), scope)  # noqa: S102
    for circuit, listed in scope["CASES"]:
        scope["test_acceptance"](circuit, listed)


def test_publish_is_blocked_until_checks_pass():
    sample = checks.SAMPLES[0]
    spec = draft.by_rules(sample["need"]).model_dump()
    assert client.post("/api/publish", json={"spec": spec, "examples": []}).status_code == 409
    url = client.post("/api/publish", json={"spec": spec, "examples": sample["examples"]}).json()["url"]
    assert {r["id"] for r in client.get(url).json()["rows"]} >= {"CKT-103", "CKT-104"}


def test_unreadable_need_is_explained(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/draft", json={"need": "make the network nicer please"})
    assert r.status_code == 422 and "limit" in r.json()["detail"]
