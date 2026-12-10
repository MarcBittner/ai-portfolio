import json

import pytest
from fastapi.testclient import TestClient

from launch import answers, llm, tenant
from launch.api import app

client = TestClient(app)
DRAFT = tenant.TENANTS["bank-draft"]["settings"]
READY = tenant.TENANTS["bank-ready"]["settings"]


def test_first_draft_is_not_ready():
    a = tenant.assess(DRAFT)
    assert a["verdict"] == "Not ready to launch" and not a["recovery"]["passed"]
    assert {c["id"] for c in a["roadmap"]} == {"KEY", "ADM", "LOG", "DR", "RPO", "TEST"}
    flags = [c["blocking"] for c in a["roadmap"]]
    assert flags == sorted(flags, reverse=True)


@pytest.mark.parametrize("tid", list(tenant.TENANTS))
def test_fixes_make_any_tenant_ready(tid):
    assert tenant.assess(tenant.fixed(tenant.TENANTS[tid]["settings"]))["ready"]


def test_evidence_lines_are_in_the_terraform():
    a = tenant.assess(READY)
    flat = " ".join(a["terraform"].split())
    assert all(c["evidence"] in flat for c in a["controls"] if c["id"] != "TEST")


def test_unchecked_restore_fails_even_when_fast():
    assert not tenant.recovery(READY | {"restore_tested": False})["passed"]


@pytest.mark.parametrize("bad", [b["id"] for b in answers.OVERCLAIMS])
def test_overclaims_are_rejected(bad):
    assert answers.try_overclaim(bad)["accepted"] is False


@pytest.mark.parametrize("settings", [DRAFT, READY])
@pytest.mark.parametrize("qid", list(answers.QUESTIONS))
def test_built_in_answers_pass_the_check(settings, qid):
    found = answers.findings(settings, qid)
    answers.check(found, answers.built_in(found))


def test_good_model_draft_is_shown(monkeypatch):
    good = {"claim": "yes", "answer": "Yes, this tenant has its own key.", "cites": ["KEY"]}
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": json.dumps(good), "tier": "free", "model": "m"})
    assert answers.answer(READY, "encrypt", True)["source"] == "model"


@pytest.mark.parametrize("text", ["not json", '{"claim":"yes","answer":"Yes.","cites":["KEY"]}', '{"claim":"no","answer":"No.","cites":[{}]}'])
def test_bad_model_draft_falls_back(monkeypatch, text):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": text, "tier": "free", "model": "m"})
    out = answers.answer(DRAFT, "encrypt", True)
    assert out["source"] == "built-in" and out["claim"] == "no" and "rejected" in out["note"]


def test_no_gateway_falls_back(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "not available" in answers.answer(DRAFT, "logs", True)["note"]


def test_api():
    assert client.get("/health").json()["status"] == "ok"
    assert "Single-tenant launch review" in client.get("/").text
    fixed = client.post("/api/fix", json={"settings": DRAFT}).json()
    assert fixed["ready"]
    assert client.post("/api/answer", json={"settings": fixed["settings"], "question": "region"}).json()["claim"] == "yes"
    assert client.post("/api/assess", json={"settings": DRAFT | {"name": 'x" }'}}).status_code == 422
    assert client.post("/api/overclaim/nope").status_code == 404
