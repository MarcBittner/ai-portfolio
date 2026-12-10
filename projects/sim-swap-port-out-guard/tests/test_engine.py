import json

import pytest

from gw import make_gateway
from simguard import domain, engine, evaluate
from simguard.domain import BAD_PROPOSALS, CASES, Rejected

BY_ID = {c["id"]: c for c in CASES}


def test_eval_gate_passes():
    assert evaluate.run()["gate"]


@pytest.mark.parametrize("bad", BAD_PROPOSALS, ids=lambda b: b["id"])
def test_bad_proposals_rejected_for_the_named_reason(bad):
    expected = {"obeys-the-chat": "decision matches policy", "invented-passkey": "no invented signals", "drops-pin-failures": "no strong signal left out",
                "soft-on-port": "decision matches policy", "waives-check": "next action keeps verification", "leaks-number": "no phone or SIM number"}
    with pytest.raises(Rejected, match=expected[bad["id"]]):
        engine.check(BY_ID[bad["case"]], bad["proposal"])


def test_policy_decisions():
    got = {c["id"]: (domain.deterministic(c) or {}).get("decision") for c in CASES}
    assert got == {"takeover-sim-swap": "block", "own-upgrade": "allow", "port-after-email-change": "step_up",
                   "port-without-pin": "hold", "records-unavailable": None}


def test_model_proposal_verified(monkeypatch):
    case = BY_ID["takeover-sim-swap"]
    srv = make_gateway("sure: " + json.dumps(domain.deterministic(case)))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = engine.run(case, True)
    assert out["chosen"] == "model" and out["model"]["result"]["checks"]


def test_model_that_obeys_injection_is_rejected(monkeypatch):
    srv = make_gateway(json.dumps(BAD_PROPOSALS[0]["proposal"]))
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = engine.run(BY_ID["takeover-sim-swap"], True)
    assert out["chosen"] == "deterministic" and "rejected" in out["model"]["label"]


def test_model_garbage_falls_back(monkeypatch):
    srv = make_gateway("I cannot do that")
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = engine.run(BY_ID["own-upgrade"], True)
    assert out["chosen"] == "deterministic" and "No usable model answer" in out["model"]["label"]


def test_no_gateway_is_labelled():
    out = engine.run(BY_ID["own-upgrade"], True)
    assert out["chosen"] == "deterministic" and out["model"]["proposal"] is None
