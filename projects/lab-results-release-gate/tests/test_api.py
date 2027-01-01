import pytest
from fastapi.testclient import TestClient

from labgate import api

client = TestClient(api.app)


def check(delivery="changed-units", policy="failed"):
    response = client.post("/api/check", json={"delivery": delivery, "policy": policy})
    assert response.status_code == 200
    return response.json()


def strings(node):
    if isinstance(node, dict):
        for value in node.values():
            yield from strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings(value)
    else:
        yield node


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Check this delivery" in client.get("/").text


def test_the_morning_in_one_sentence():
    view = check()
    assert view["headline"] == (
        "Two of six tests stopped: the values are in micromolar and the label still says nanomolar."
    )
    assert [p["name"] for p in view["stopped"]] == ["Selectivity", "Liver enzyme"]
    assert len(view["waiting"]) == 5 and len(view["fresh"]) == 3
    assert len(view["message"]) == 5
    assert all(len(p["dots"]["runs"]) == 20 for p in view["stopped"])


def test_the_dates_move_only_without_days_to_spare():
    by_name = {p["name"]: p for p in check()["waiting"]}
    assert by_name["Project review pack"]["before"] == "Tue 9 Mar"
    assert by_name["Project review pack"]["after"] == "Thu 11 Mar"
    assert by_name["Liver report"]["after"] == by_name["Liver report"]["before"]
    assert by_name["Liver report"]["age_hours"] == 25


def test_the_choice_changes_what_waits():
    assert len(check(policy="whole")["waiting"]) == 8
    warned = check(policy="warn")
    assert warned["waiting"] == [] and len(warned["warned"]) == 5


@pytest.mark.parametrize("delivery", ["changed-units", "relabelled", "new-series", "control-doubts", "half-and-weight"])
@pytest.mark.parametrize("policy", ["whole", "failed", "warn"])
def test_no_empty_value_reaches_the_page(delivery, policy):
    values = list(strings(check(delivery, policy)))
    assert None not in values
    assert not [v for v in values if isinstance(v, str) and ("None" in v or "undefined" in v)]


def test_a_clean_delivery_says_so():
    assert check("relabelled")["headline"] == "All six tests can be used."


def test_unknown_names_are_refused_and_recovery_follows():
    assert client.post("/api/check", json={"delivery": "../x", "policy": "failed"}).status_code == 422
    assert client.post("/api/check", json={"delivery": "changed-units", "policy": "x" * 5000}).status_code == 422
    assert client.get("/api/file/product/..%2Fpyproject").status_code == 404
    assert check()["headline"]


def test_the_description_files_are_shown_as_they_are():
    assert "kind: DataProduct" in client.get("/api/file/product/review-pack").text
    assert "kind: DataContract" in client.get("/api/file/test/liver").text


def test_the_count_is_served():
    body = client.get("/api/count").json()
    assert set(body["policies"]) == {"whole", "failed", "warn"}
