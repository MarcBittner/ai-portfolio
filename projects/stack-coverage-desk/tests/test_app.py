import json

from fastapi.testclient import TestClient

from stackcover.api import app
from stackcover.policy import SAMPLE

client = TestClient(app)


def state(**body):
    r = client.post("/api/state", json=body)
    assert r.status_code == 200
    return r.json()


def stack(d, sid):
    return next(s for s in d["stacks"] if s["id"] == sid)


def findings(doc):
    return client.post("/api/policy", json={"text": doc if isinstance(doc, str) else json.dumps(doc)}).json()


def test_a_system_with_no_cards_is_in_scope_while_it_shares_with_one():
    assert stack(state(), "util")["scope"] == "in"
    assert stack(state(fixes=[{"stack": "util", "fix": "separate"}]), "util")["scope"] == "out"


def test_hosted_card_page_reduces_scope_and_kept_numbers_stay_a_task():
    d = state(fixes=[{"stack": "cash", "fix": "hosted"}])
    assert stack(d, "cash")["scope"] == "reduced"
    assert "Purge" in d["notes"][0]
    assert d["totals"]["in_scope"] == state()["totals"]["in_scope"] - 1
    assert d["totals"]["risk"] < state()["totals"]["risk"]


def test_the_plan_stays_inside_capacity_and_never_plans_a_blocked_control():
    for weeks in (0, 8, 200):
        d = state(weeks=weeks)
        assert sum(p["weeks"] for p in d["plan"]) <= weeks
        assert d["totals"]["after"] == d["totals"]["risk"] - sum(p["removes"] for p in d["plan"])
        assert ("util", "Server and device") not in {(p["id"], p["layer"]) for p in d["plan"]}
    assert state(weeks=0)["plan"] == []
    assert len(state(weeks=200)["blocked"]) == 2


def test_closing_a_control_lowers_the_risk_of_that_stack():
    done = state(controls=[{"stack": "oldpay", "layer": "application", "value": 2}])
    assert stack(done, "oldpay")["risk"] < stack(state(), "oldpay")["risk"]


def test_sample_policy_findings_name_the_statement():
    found = findings(SAMPLE)["findings"]
    assert {f["statement"] for f in found} == {"Deploy", "Support"}
    assert any("route to admin" in f["problem"] for f in found)


def test_a_tight_policy_is_quiet_and_a_bad_one_names_the_field():
    tight = {"Statement": [{"Effect": "Allow", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::bills/*"}]}
    assert findings(tight) == {"error": None, "findings": []}
    for bad in ("nonsense", "[" * 9000, '{"Statement": [1]}'):
        assert findings(bad)["error"].startswith("policy:")
    assert client.post("/api/state", json={"weeks": -1}).json()["detail"][0]["loc"] == ["body", "weeks"]
