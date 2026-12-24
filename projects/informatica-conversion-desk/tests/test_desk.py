import pytest
from fastapi.testclient import TestClient

from convdesk import plan
from convdesk.api import app
from convdesk.convert import RULES, check_draft, convert
from convdesk.estate import SIZE, estate
from convdesk.mapping import read
from convdesk.verify import compare

client = TestClient(app)
FIRST = {m["shape"]: m for m in estate()[:7]}
FIX = "REPLACE(REPLACE(PHONE, '-', ''), ' ', '')"


@pytest.mark.parametrize("shape", ["staging", "lookup", "latest", "rollup", "upsert"])
def test_literal_fails_and_rules_pass(shape):
    m = read(FIRST[shape]["xml"])
    assert m.pattern == shape
    assert not compare(m, convert(m, set(), {})["select"])["passed"]
    assert compare(m, convert(m, set(RULES), {})["select"])["passed"]


def test_each_listed_rule_is_needed():
    for shape, needs in plan.NEEDS.items():
        for rule in needs:
            m = read(FIRST[shape]["xml"])
            assert not compare(m, convert(m, set(needs) - {rule}, {})["select"])["passed"], (shape, rule)


def test_inventory_counts_every_mapping():
    assert sum(plan.inventory().values()) == SIZE == len(estate())


def test_draft_goes_through_the_row_test():
    body = {"xml": FIRST["drafted"]["xml"]}
    assert client.post("/api/test", json=body).status_code == 409
    wrong = {**body, "drafts": {"PHONE_DIGITS": "REPLACE(PHONE, '-', '')"}}
    assert client.post("/api/signoff", json=wrong).status_code == 409
    assert client.post("/api/signoff", json={**body, "drafts": {"PHONE_DIGITS": FIX}}).json()["passed"]


@pytest.mark.parametrize("bad", ["(SELECT 1)", "read_csv('/etc/passwd')", "PHONE; DROP TABLE x", "getenv('HOME')"])
def test_draft_refuses_other_sql(bad):
    with pytest.raises(ValueError):
        check_draft(bad, ["ID", "PHONE"])


def test_custom_code_and_bad_exports_are_refused():
    assert client.post("/api/convert", json={"xml": FIRST["custom"]["xml"]}).status_code == 422
    assert client.post("/api/convert", json={"xml": "<!DOCTYPE x><POWERMART/>"}).status_code == 422
    assert client.post("/api/convert", json={"xml": "not xml"}).status_code == 422


def test_model_unavailable_is_said(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/draft", json={"xml": FIRST["drafted"]["xml"]})
    assert r.status_code == 424 and "Type the SQL" in r.json()["detail"]


def test_forecast_moves_with_rules_and_people():
    base = client.post("/api/forecast", json={"engineers": 6}).json()
    ruled = client.post("/api/forecast", json={"engineers": 6, "rules": list(RULES)}).json()
    assert ruled["hours"] < base["hours"]
    assert not base["milestones"][1]["met"] and "misses June 30" in base["update"]
