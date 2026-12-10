import json

import pytest
from django.test import Client

from rxdesk import drafts, evals, llm
from rxdesk.data import CLAIMS
from rxdesk.resolver import adherence, earliest_refill, resolve

ELM = {"HTTP_X_PHARMACY": "elm-street"}
HARBOR = {"HTTP_X_PHARMACY": "harbor"}


def post(path, body=None, headers=ELM):
    return Client().post(path, json.dumps(body or {}), content_type="application/json", **headers)


def test_eval_gate_passes():
    result = evals.run()
    assert result["gate"] == "pass", [r for r in result["rows"] if not r["ok"]]


def test_refill_date_is_75_percent_of_days_supply():
    assert earliest_refill("2026-02-14", 30).isoformat() == "2026-03-09"


@pytest.mark.parametrize("claim", [c for rows in CLAIMS.values() for c in rows], ids=lambda c: c["ref"])
def test_every_template_passes_the_checker(claim):
    view = {**claim, "pharmacy": "Elm Street Pharmacy"}
    fix = resolve(claim["reject_code"], claim["facts"])
    assert drafts.check(drafts.template(view, fix), view, fix) == []


def test_adherence_counts_gaps_and_carries_early_refills():
    run_out, pdc = adherence([["2026-01-01", 30], ["2026-01-21", 30]])
    assert (run_out.isoformat(), pdc) == ("2026-03-02", 100)
    run_out, pdc = adherence([["2026-01-01", 30]])
    assert (run_out.isoformat(), pdc) == ("2026-01-31", 50)


def test_bad_model_draft_is_replaced(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("RX-1048: your Metformin is approved.", "test model"))
    claim = evals.claim_view("RX-1048")
    out = drafts.draft(claim, resolve("79", claim["facts"]))
    assert out["rejected"]["problems"]
    assert "Metformin" not in out["text"]


def test_work_then_approve_pays_the_claim(seeded):
    worked = post("/api/claims/RX-1042/work").json()
    assert worked["fix"]["action"] == "fix_member_id"
    res = post("/api/claims/RX-1042/approve", {"message": worked["draft"]["text"]})
    assert res.status_code == 200
    assert res.json()["claim"]["status"] == "paid"
    assert [e["action"] for e in res.json()["claim"]["events"]] == ["proposed", "approved", "paid"]


def test_second_approval_is_refused(seeded):
    msg = post("/api/claims/RX-1042/work").json()["draft"]["text"]
    assert post("/api/claims/RX-1042/approve", {"message": msg}).status_code == 200
    assert post("/api/claims/RX-1042/approve", {"message": msg}).status_code == 409


def test_override_needs_a_reason(seeded):
    msg = post("/api/claims/RX-1044/work").json()["draft"]["text"]
    assert post("/api/claims/RX-1044/approve", {"message": msg}).status_code == 422
    ok = post("/api/claims/RX-1044/approve", {"message": msg, "reason": "INR checked, prescriber aware"})
    assert ok.json()["claim"]["status"] == "paid"


def test_edited_message_is_checked_again(seeded):
    res = post("/api/claims/RX-1048/approve", {"message": "RX-1048: you should double your dose."})
    assert res.status_code == 422
    assert res.json()["problems"]


@pytest.mark.parametrize("ref,status", [
    ("RX-1041", "paid"), ("RX-1045", "paid"), ("RX-1046", "waiting"), ("RX-1047", "waiting"), ("RX-1048", "scheduled"),
    ("RF-3001", "waiting"), ("RF-3002", "waiting"),
])
def test_outcomes(seeded, ref, status):
    msg = post(f"/api/claims/{ref}/work").json()["draft"]["text"]
    res = post(f"/api/claims/{ref}/approve", {"message": msg, "reason": "confirmed travel dates with patient"})
    assert res.json()["claim"]["status"] == status, res.json()


def test_one_pharmacy_cannot_touch_anothers_claim(seeded):
    assert post("/api/claims/RX-1042/work", headers=HARBOR).status_code == 404
    assert post("/api/claims/RX-1042/approve", {"message": "x"}, headers=HARBOR).status_code == 404
    refs = [c["ref"] for c in Client().get("/api/claims", **HARBOR).json()["claims"]]
    assert refs == ["RX-2201", "RX-2202", "RX-2203"]
    assert post("/api/claims/RX-1042/work", headers={}).status_code == 403


def test_bad_bodies_are_rejected(seeded):
    assert Client().post("/api/claims/RX-1042/check", "nope", content_type="application/json", **ELM).status_code == 400
    assert post("/api/claims/RX-1042/check", {"message": 5}).status_code == 400
