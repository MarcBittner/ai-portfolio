import copy
import json
import random

import pytest
from fastapi.testclient import TestClient

from conftest import TODAY, account, as_export, bucket, can_read, public, service
from wavegate import sample
from wavegate.main import app

client = TestClient(app, raise_server_exceptions=False)


def post(export="plan", register=None, path="/api/advise"):
    return client.post(path, json={"export": export, "register": register or sample.register(TODAY)})


def after_agreeing(stage_day, **hours):
    reg = sample.register(TODAY)
    for t in reg["team"]:
        t["hours_per_week"] = hours.get(t["discipline"], t["hours_per_week"])
    work = post(register=reg).json()["plan"]["work"]
    reg["agreed"] = [{"id": w["id"], "text": w["change"], "closes": w["closes"]} for w in work]
    reg["designs"] += [w["design"] for w in work if w["design"]]
    reg["as_of"] = f"2027-01-{4 + stage_day:02d}"
    return reg


def test_health_page_and_sample():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Migration wave go/no-go" in client.get("/").text
    s = client.get("/api/sample").json()
    assert [x["export"] for x in s["stages"]] == ["plan", "state-wednesday", "state-friday"]
    assert post(register=s["register"]).json()["plan"]["hold"] == ["edi-gateway"]
    assert client.get("/api/exports/plan.json").json()["planned_values"]
    assert client.get("/api/exports/..%2fmain.json").status_code == 404


def test_signing_needs_a_state_and_respects_must_go():
    refused = post("plan", path="/api/sign")
    assert refused.status_code == 409 and "state export" in refused.json()["detail"]
    reg = after_agreeing(9)
    reg["workloads"][0]["call"] = "must"
    refused = post("state-wednesday", reg, "/api/sign")
    assert refused.status_code == 409 and "address-book" in refused.json()["detail"]


def test_wednesday_can_be_signed_without_the_exposed_data_and_says_so():
    signed = post("state-wednesday", after_agreeing(9), "/api/sign").json()
    assert signed["go"] == ["claims-portal", "proof-archive", "route-planner", "driver-pay", "depot-scan-ingest"]
    assert "**Act now:** label-render" in signed["memo"]


def test_friday_is_signed_with_the_risk_that_is_carried():
    signed = post("state-friday", after_agreeing(11), "/api/sign").json()
    assert signed["hold"] == ["edi-gateway"] and len(signed["go"]) == 8
    assert "EX-104, accepted by Director, depot systems" in signed["memo"]
    assert "Act now" not in signed["memo"]


def test_a_change_agreed_for_something_never_deployed_is_not_confirmed():
    r = post("state-friday", after_agreeing(11, Network=6)).json()
    states = {c["id"]: c["state"] for c in r["agreed"] if "edi_gateway" in c["id"]}
    assert len(states) == 2 and set(states.values()) == {"not done"}


def test_withdrawing_an_exception_reopens_its_finding():
    reg = sample.register(TODAY)
    reg["exceptions"][1]["withdrawn"] = True
    row = next(w for w in post(register=reg).json()["workloads"] if w["name"] == "label-render")
    assert [r["text"] for r in row["reasons"]] == ["Broad role on the whole project"]


def test_own_export_without_a_register():
    own = as_export([account("shop"), service("shop", "INGRESS_TRAFFIC_ALL"), public("shop"), bucket("shop", label=None), can_read("shop", "shop")])
    r = post(own, sample.blank(TODAY)).json()
    assert [(w["name"], w["now"]) for w in r["workloads"]] == [("shop", "hold")]
    rules = {f["rule"] for f in r["workloads"][0]["findings"]}
    assert rules == {"ING-ALL", "REVIEW", "PERIMETER", "AUDIT"}
    assert r["paths"][0]["verdict"] == "review" and r["unscanned"] == ["shop"]


@pytest.mark.parametrize(
    ("export", "words"),
    [
        ([], "not a Terraform export"),
        ({}, "planned_values"),
        ({"version": 4, "serial": 3, "lineage": "x"}, "raw state file"),
        ({"values": {}}, "no root module"),
        ({"values": {"root_module": {"resources": [{"address": "aws_s3_bucket.a", "type": "aws_s3_bucket"}]}}}, "no Google Cloud"),
        ({"values": {"root_module": {"resources": [3]}}}, "no address"),
        ({"planned_values": {"root_module": {}}, "errored": True}, "errored"),
    ],
)
def test_wrong_exports_are_explained(export, words):
    r = post(export)
    assert r.status_code == 422 and words in r.json()["detail"]


def test_wrong_registers_and_requests_are_explained():
    def broken(**kw):
        return post(register=sample.register(TODAY) | kw)

    assert "before the planning date" in broken(cutover="2026-01-01").json()["detail"]
    assert "team.0.hours_per_week" in broken(team=[{"discipline": "Cloud", "hours_per_week": -1}]).json()["detail"]
    assert "listed twice" in broken(team=[{"discipline": "Cloud", "hours_per_week": 1}] * 2).json()["detail"]
    assert broken(surprise=1).status_code == 422
    assert post("nope").status_code == 404
    assert client.post("/api/advise", content=b"{").status_code == 422
    assert client.post("/api/advise", content=b"[" * 100_000).status_code == 422
    assert client.post("/api/advise", content=b" " * 6_000_001).status_code == 413


def test_damaged_exports_never_crash_the_server():
    """Put a value of the wrong kind in 250 random places of a real export."""
    rng = random.Random(7)
    good = json.loads(sample.export_text("state-wednesday"))
    junk = [None, 0, "", "x", [], {}, [None], [[1]], {"a": 1}, True, -5, "0.0.0.0/0"]
    for _ in range(250):
        bad = copy.deepcopy(good)
        for _ in range(4):
            here = bad["values"]["root_module"]
            while True:
                keys = list(here) if isinstance(here, dict) else list(range(len(here)))
                key = rng.choice(keys)
                if isinstance(here[key], (dict, list)) and here[key] and rng.random() < 0.85:
                    here = here[key]
                    continue
                here[key] = copy.deepcopy(rng.choice(junk))
                break
        r = post(bad)
        assert r.status_code in {200, 422}, r.text
