import json

from fastapi.testclient import TestClient

from ticketdesk import findings, iam, tickets
from ticketdesk.api import app

client = TestClient(app)


def gitlab(**over):
    facts = {"controlled": "yes", "us_person": "yes", "manager_ok": "yes", "owner_ok": "yes", "duplicate": "no"} | over
    return tickets.decide("gitlab_access", facts)["verdict"]


def test_controlled_data_needs_a_proven_us_person():
    assert gitlab() == "DO IT"
    assert gitlab(us_person="unknown") == "WAIT"
    assert gitlab(us_person="no") == "REFUSE"
    assert gitlab(controlled="unknown", us_person="unknown") == "WAIT"


def test_no_approval_no_admin():
    facts = {"group": "yes", "manager_ok": "yes", "owner_ok": "yes", "privileged": "yes", "senior_ok": "no"}
    assert tickets.decide("account", facts)["verdict"] == "WAIT"
    assert tickets.decide("account", facts | {"senior_ok": "yes"})["verdict"] == "DO IT"


def test_unasked_facts_never_pass_a_gate():
    for kind in tickets.KINDS:
        assert tickets.decide(kind, {})["verdict"] != "DO IT"


def test_region_guardrail_wins_over_the_grant():
    result = iam.trace(**iam.SAMPLE)
    assert (result["verdict"], result["layer"]) == ("DENIED", "Service control policy")
    west = iam.SAMPLE | {"region": "us-gov-west-1", "resource": iam.SAMPLE["resource"].replace("east", "west")}
    assert iam.trace(**west)["verdict"] == "ALLOWED"


def test_unknown_condition_is_not_guessed():
    grant = {"Statement": [{"Effect": "Allow", "Action": "*", "Resource": "*", "Condition": {"Bool": {"aws:MultiFactorAuthPresent": "true"}}}]}
    sample = iam.SAMPLE | {"region": "us-gov-west-1", "permission_set": json.dumps(grant)}
    assert iam.trace(**sample)["verdict"] == "CANNOT DECIDE"


def test_critical_and_exposed_first():
    assert [r["id"] for r in findings.order(findings.SAMPLE)["rows"]][:2] == ["F-04", "F-02"]


def test_wrong_input_names_the_field():
    bad = client.post("/api/findings", json={"csv": findings.SAMPLE.replace(",3\n", ",soon\n")})
    assert bad.status_code == 422 and "days_open" in bad.json()["detail"]
    bad = client.post("/api/access", json=iam.SAMPLE | {"scp": "{"})
    assert bad.status_code == 422 and bad.json()["detail"].startswith("scp")
    assert client.post("/api/decide", json={"kind": "nope"}).status_code == 422
