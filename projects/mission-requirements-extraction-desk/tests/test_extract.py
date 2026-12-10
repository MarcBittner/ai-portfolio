import json

import pytest

from gw import make_gateway
from mreq import evaluate, model
from mreq.data import MISSIONS
from mreq.design import size
from mreq.extract import Rejected, extract, verify_claim

WILD = MISSIONS[0]["docs"]


def doc(text):
    return [{"id": "d", "text": text}]


def test_eval_gate():
    assert evaluate.run()["gate"]


def test_conflict_keeps_both_values_and_no_answer():
    mass = extract(WILD)["payload_mass_kg"]
    assert mass["status"] == "conflict" and mass["candidates"] == [18, 21.5] and mass["value"] is None


def test_hedged_and_range_are_unclear():
    assert extract(doc("Payload mass is probably 30 kg."))["payload_mass_kg"]["status"] == "unclear"
    r = extract(doc("Payload mass: 25 to 35 kg."))["payload_mass_kg"]
    assert r["status"] == "unclear" and r["candidates"] == [25, 35]


def test_peak_power_is_not_average_power():
    assert extract(doc("Peak power: 90 W."))["payload_power_w"]["status"] == "missing"


@pytest.mark.parametrize("bad", evaluate.BAD_PROPOSALS, ids=lambda b: b["id"])
def test_wrong_proposals_rejected(bad):
    assert not evaluate.try_bad(bad)["accepted"]


def test_non_dict_and_non_number_rejected():
    for claim in ("x", {"field": "payload_mass_kg", "doc": "payload-icd", "quote": "Instrument mass including harness: 21.5 kg.", "value": "heavy"}):
        with pytest.raises(Rejected):
            verify_claim(WILD, claim)


def test_no_bus_fits():
    r = {"payload_mass_kg": 900, "payload_power_w": 10, "pointing_deg": 1, "data_gb_per_day": 1,
         "orbit_altitude_km": 500, "design_life_years": 1}
    assert size(r)["chosen"] is None


def test_model_claims_are_verified_one_by_one(monkeypatch):
    reply = json.dumps([
        {"field": "payload_mass_kg", "value": 21.5, "doc": "payload-icd", "quote": "Instrument mass including harness: 21.5 kg."},
        {"field": "payload_power_w", "value": 40, "doc": "payload-icd", "quote": "Power is 40 W."},
    ]) + ' {"field": "cut off'
    srv = make_gateway(reply)
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{srv.server_port}")
    out = model.run(WILD, extract(WILD))
    srv.shutdown()
    assert out["used"] and len(out["accepted"]) == 1 and out["rejected"][0]["reason"] == "the quote is not in that document"


def test_model_unavailable_is_labelled():
    assert model.run(WILD, extract(WILD))["used"] is False
