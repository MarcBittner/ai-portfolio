import json

import pytest
from django.test import Client

from vetrad import drafts, evals, llm
from vetrad.data import STUDIES
from vetrad.resolver import resolve

LAKE = {"HTTP_X_PRACTICE": "lakeside"}
RIDGE = {"HTTP_X_PRACTICE": "ridge"}


def post(path, body=None, headers=LAKE):
    return Client().post(path, json.dumps(body or {}), content_type="application/json", **headers)


def test_eval_gate_passes():
    result = evals.run()
    assert result["gate"] == "pass", [r for r in result["rows"] if not r["ok"]]


@pytest.mark.parametrize("study", [s for rows in STUDIES.values() for s in rows], ids=lambda s: s["ref"])
def test_every_template_passes_the_checker(study):
    view = {**study, "practice": "Lakeside Emergency Animal Hospital"}
    fix = resolve(study["flag"], study["facts"])
    assert drafts.check(drafts.template(view, fix), view, fix) == []


def test_bad_model_draft_is_replaced(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("VR-4103: definitely a fracture.", "test model"))
    study = evals.study_view("VR-4103")
    out = drafts.draft(study, resolve(study["flag"], study["facts"]))
    assert out["rejected"]["problems"]
    assert "definitely" not in out["text"]


@pytest.mark.parametrize("ref,action,status", [
    ("VR-4101", "page_stat", "waiting"), ("VR-4102", "page_with_caveat", "waiting"),
    ("VR-4104", "radiologist_first", "waiting"), ("VR-4105", "request_repeat_views", "waiting"),
    ("VR-4106", "withhold_ai", "waiting"), ("VR-4107", "radiologist_first", "waiting"),
    ("VR-4103", "publish_overlay", "published"), ("VR-4108", "publish_normal", "published"),
])
def test_outcomes(seeded, ref, action, status):
    worked = post(f"/api/studies/{ref}/work").json()
    assert worked["fix"]["action"] == action
    res = post(f"/api/studies/{ref}/approve", {"message": worked["draft"]["text"]})
    assert res.json()["study"]["status"] == status, res.json()
    assert [e["action"] for e in res.json()["study"]["events"]] == ["proposed", "approved", status]


def test_early_publish_needs_a_reason(seeded):
    msg = post("/api/studies/VR-4109/work").json()["draft"]["text"]
    assert post("/api/studies/VR-4109/approve", {"message": msg}).status_code == 422
    ok = post("/api/studies/VR-4109/approve", {"message": msg, "reason": "Referring vet needs it for the owner call"})
    assert ok.json()["study"]["status"] == "published"


def test_second_approval_is_refused(seeded):
    msg = post("/api/studies/VR-4101/work").json()["draft"]["text"]
    assert post("/api/studies/VR-4101/approve", {"message": msg}).status_code == 200
    assert post("/api/studies/VR-4101/approve", {"message": msg}).status_code == 409


def test_edited_message_is_checked_again(seeded):
    res = post("/api/studies/VR-4103/approve", {"message": "VR-4103: definitely a fracture, no radiologist needed."})
    assert res.status_code == 422
    assert res.json()["problems"]


def test_one_practice_cannot_touch_anothers_study(seeded):
    assert post("/api/studies/VR-4101/work", headers=RIDGE).status_code == 404
    assert post("/api/studies/VR-4101/approve", {"message": "x"}, headers=RIDGE).status_code == 404
    refs = [s["ref"] for s in Client().get("/api/studies", **RIDGE).json()["studies"]]
    assert refs == ["VR-5201", "VR-5202", "VR-5203"]
    assert post("/api/studies/VR-4101/work", headers={}).status_code == 403


def test_bad_bodies_are_rejected(seeded):
    assert Client().post("/api/studies/VR-4101/check", "nope", content_type="application/json", **LAKE).status_code == 400
    assert post("/api/studies/VR-4101/check", {"message": 5}).status_code == 400
