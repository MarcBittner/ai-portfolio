"""The Web API form, the connector definition, and the closed routes."""

import pytest
from helpers import Visitor

from agentcheck import data

API = "/api/data/v9.2"


@pytest.fixture
def caller(server):
    session = server.app.new_session()
    visitor = Visitor(server)

    def call(who, method, path, body=None, headers=None):
        sent = {"Authorization": f"Bearer {session.tokens[who]}", **(headers or {})}
        return visitor.call(method, API + path, body, sent)

    call.session = session
    return call


def find(caller, who, name, **headers):
    return caller(who, "GET", f"/accounts?$filter=name%20eq%20'{name.replace(' ', '%20')}'", headers=headers or None)


def test_secured_columns_need_a_profile_on_top_of_the_record(caller):
    row = find(caller, "tom", "Alder Dental")[1]["value"][0]
    assert row["creditlimit"] is None and row["new_privatephone"] is None and row["name"] == "Alder Dental"
    row = find(caller, "priya", "Alder Dental")[1]["value"][0]
    assert row["creditlimit"] == 12000


def test_read_and_update_of_a_secured_column_are_separate(caller):
    row = find(caller, "priya", "Alder Dental")[1]["value"][0]
    path = f"/accounts({row['accountid']})"
    status, body = caller("priya", "PATCH", path, {"creditlimit": 1}, {"If-Match": row["@odata.etag"]})
    assert status == 403 and "error" in body


def test_if_match_with_an_old_version_is_412_and_writes_nothing(caller):
    row = find(caller, "tom", "Alder Dental")[1]["value"][0]
    path = f"/accounts({row['accountid']})"
    assert caller("tom", "PATCH", path, {"new_servicelevel": "Gold"}, {"If-Match": row["@odata.etag"]})[0] == 204
    status, body = caller("tom", "PATCH", path, {"new_servicelevel": "Standard"}, {"If-Match": row["@odata.etag"]})
    assert status == 412 and body["error"]["code"]
    assert caller("tom", "GET", path)[1]["new_servicelevel"] == "Gold"


def test_acting_for_a_person_gives_only_what_both_may_do(caller):
    person = data.object_id("priya")
    row = find(caller, "svc_test", "Alder Dental", CallerObjectId=person)[1]["value"][0]
    assert row["creditlimit"] is None  # Priya may, the service account was never given it
    assert find(caller, "svc_test", "Birchfield Bakery", CallerObjectId=person)[1]["value"] == []  # Priya may not
    assert find(caller, "tom", "Alder Dental", CallerObjectId=person)[0] == 403  # only a service account may act


def test_the_connector_definition_matches_the_real_answers(caller, server):
    status, spec = Visitor(server).call("GET", "/connector.json")
    assert status == 200 and spec["swagger"] == "2.0" and spec["basePath"] == API
    row = find(caller, "priya", "Alder Dental")[1]
    matches(spec, spec["paths"]["/accounts"]["get"]["responses"]["200"]["schema"], row)
    account = row["value"][0]
    path = f"/accounts({account['accountid']})"
    matches(spec, spec["paths"]["/accounts({accountid})"]["get"]["responses"]["200"]["schema"], caller("priya", "GET", path)[1])
    incidents = caller("priya", "GET", f"/incidents?$filter=_customerid_value%20eq%20{account['accountid']}%20and%20statecode%20eq%200&$count=true")[1]
    matches(spec, spec["paths"]["/incidents"]["get"]["responses"]["200"]["schema"], incidents)
    status, error = caller("priya", "PATCH", path, {"new_servicelevel": "Gold"}, {"If-Match": 'W/"1"'})
    matches(spec, spec["paths"]["/accounts({accountid})"]["patch"]["responses"][str(status)]["schema"], error)


def matches(spec, schema, value):
    if "$ref" in schema:
        schema = spec["definitions"][schema["$ref"].split("/")[-1]]
    kinds = {"object": dict, "array": list, "string": str, "integer": int}
    if value is None:
        assert schema.get("x-nullable"), schema
        return
    assert isinstance(value, kinds[schema["type"]]), (schema, value)
    if schema["type"] == "object":
        assert set(value) <= set(schema["properties"]), set(value) - set(schema["properties"])
        for key, item in value.items():
            matches(spec, schema["properties"][key], item)
    if schema["type"] == "array":
        for item in value:
            matches(spec, schema["items"], item)


PUBLIC = {"/", "/static/(app\\.js|style\\.css|adaptivecards\\.min\\.js|adaptivecards\\.LICENSE\\.txt)", "/health",
          "/api/options", "/api/ask", "/api/decide", "/api/meanwhile", "/api/reset", "/connector.json",
          "/evaluation.csv"}
PROTECTED = {"accounts": ["GET"], "accounts\\(([0-9a-f-]{36})\\)": ["GET", "PATCH"], "incidents": ["GET"]}


def test_every_route_is_listed(server):
    closed = {(r.method, r.pattern) for r in server.app.routes if not r.public}
    assert closed == {(m, f"{API.replace('.', chr(92) + '.')}/{p}") for p, ms in PROTECTED.items() for m in ms}
    assert {r.pattern.replace("\\.", ".") for r in server.app.routes if r.public} == {p.replace("\\.", ".") for p in PUBLIC}


@pytest.mark.parametrize("path", ["/accounts", f"/accounts({data.account_id('alder')})", "/incidents"])
@pytest.mark.parametrize("method", ["GET", "PATCH", "POST", "DELETE"])
def test_protected_routes_stay_closed_without_a_token(server, path, method):
    plain = API + path
    variants = [plain, plain.replace("/api", "/%61pi"), plain.replace("/data", "//data"), "/" + plain,
                plain.upper(), plain + "/"]
    for variant in variants:
        status, body = Visitor(server).call(method, variant, {"new_servicelevel": "Gold"} if method != "GET" else None)
        assert status in (401, 404, 405), (method, variant, status)
        assert "Alder" not in str(body)


def test_health(server):
    assert Visitor(server).call("GET", "/health")[0] == 200
