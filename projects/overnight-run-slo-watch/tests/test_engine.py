import json

import pytest

from gate import domain, engine, evaluate
from gate.domain import BAD_PROPOSALS, CASES, Rejected
from gw import make_gateway


def test_eval_gate_passes():
    assert evaluate.run()["gate"]


@pytest.mark.parametrize("bad", BAD_PROPOSALS, ids=lambda b: b["id"])
def test_bad_proposals_rejected(bad):
    case = next(c for c in CASES if c["id"] == bad["case"])
    with pytest.raises(Rejected):
        engine.check(case, bad["proposal"])


def test_every_case_answers_or_abstains():
    for c in CASES:
        det = domain.deterministic(c)
        assert (det is None) == (c["id"] in domain.ABSTAIN)


def test_model_proposal_verified(monkeypatch):
    case = next(c for c in CASES if c["id"] not in domain.ABSTAIN)
    good = domain.deterministic(case)
    srv = make_gateway("sure: " + json.dumps(good))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = engine.run(case, True)
    assert out["chosen"] == "model" and out["model"]["result"]["checks"]


def test_model_garbage_falls_back(monkeypatch):
    case = next(c for c in CASES if c["id"] not in domain.ABSTAIN)
    srv = make_gateway("I cannot do that")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = engine.run(case, True)
    assert out["chosen"] == "deterministic" and "No usable model answer" in out["model"]["label"]


def test_no_gateway_is_labelled():
    case = next(c for c in CASES if c["id"] not in domain.ABSTAIN)
    out = engine.run(case, True)
    assert out["chosen"] == "deterministic" and out["model"]["proposal"] is None


@pytest.mark.parametrize("cid,action,value", [
    ("never-started", "page-never-started", 18),
    ("stalled", "page-stalled", 60),
    ("will-miss", "page-will-miss", 68),
    ("stage-failed", "page-run-failed", 215),
    ("not-landed", "page-not-landed", 68),
    ("landed-late", "ticket-late-landed", 42),
    ("staging-regression", "block-promotion", 9.2),
])
def test_alert_values(cid, action, value):
    case = next(c for c in CASES if c["id"] == cid)
    t = domain.truth(case)
    assert (t["action"], t["value"]) == (action, value)


def test_not_landed_cites_every_attempt():
    case = next(c for c in CASES if c["id"] == "not-landed")
    assert domain.truth(case)["evidence"] == ["e11", "e12", "e13"]


def test_quiet_cases_stay_quiet():
    for cid in ("on-track", "on-time", "staging-clean"):
        assert domain.truth(next(c for c in CASES if c["id"] == cid)) is None


def test_late_landing_is_ticket_not_page():
    case = next(c for c in CASES if c["id"] == "landed-late")
    assert domain.ACTIONS[domain.truth(case)["action"]][0] == "ticket"


def test_event_ids_unique():
    ids = [e["id"] for c in CASES for e in c["events"]]
    assert len(ids) == len(set(ids))
