import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from pathcheck.main import MAX_BYTES, app

web = TestClient(app, raise_server_exceptions=False)
PATHS = web.get("/api/sample").json()["paths"]


def ask(**body):
    return web.post("/api/check", json={"paths": PATHS, **body})


def verdicts(r):
    return {p["id"]: p["verdict"] for p in r.json()["paths"]}


def test_health():
    assert web.get("/health").json() == {"status": "ok"}


def test_three_ways_forward_are_counted():
    r = ask().json()
    assert r["decision"] == "stop"
    assert (r["ways"]["planned"]["good"], r["ways"]["safe"]["good"], r["ways"]["repair"]["good"]) == (8, 10, 12)


def test_using_the_repair_clears_the_change_and_one_wrong_edit_stops_it_again():
    fixed = ask().json()["ways"]["repair"]["changes"]
    assert ask(changes=fixed).json()["decision"] == "go"
    route = "aws_ec2_transit_gateway_route.acquired"
    wide = {**fixed, route: {"type": "aws_ec2_transit_gateway_route", "values": {**fixed[route]["values"], "destination_cidr_block": "10.60.64.0/18"}}}
    assert verdicts(ask(changes=wide))["eligibility"] == "breaks"


def test_every_offered_alternative_passes_too():
    for e in ask().json()["ways"]["repair"]["edits"]:
        for other in e["others"]:
            assert ask(changes=other["changes"]).json()["decision"] == "go"


def test_record_names_the_edits_and_says_it_is_no_measurement():
    fixed = ask().json()["ways"]["repair"]["changes"]
    text = web.post("/api/record", json={"paths": PATHS, "changes": fixed}).json()["text"]
    assert next(x for x in text.splitlines() if x.startswith("| Acquired examiners to the claims app")).count("works, new") == 1
    assert "12 of 12" in text and "not a measurement" in text
    assert '+ destination_cidr_block = "10.60.96.0/24"' in text
    assert "nc -vz -w 5 api.claims.internal 443" in text


@pytest.mark.parametrize(
    "body",
    [
        b"", b"{", b"[]", b'"x"', b"[" * 100000,
        json.dumps({"plan": {"resource_changes": [{"type": "aws_vpc", "address": "aws_vpc.a", "change": {"after": {"cidr_block": {"a": 1}}}}]}, "paths": 5}).encode(),
        json.dumps({"paths": [{"from": "x", "to": "y", "port": 0, "want": "open"}]}).encode(),
        json.dumps({"paths": [{"from": "x", "to": "y", "port": 1, "want": "maybe"}]}).encode(),
        json.dumps({"paths": PATHS, "changes": {"azurerm_route_table.firewall": {"values": {"id": 5, "route": ["x", 7], "name": []}}}}).encode(),
        json.dumps({"paths": PATHS, "changes": {"evil.thing": {"values": {}}}}).encode(),
        json.dumps({"paths": PATHS * 10}).encode(),
        b'{"paths": [], "changes": {"aws_vpc.contact": {"values": {"cidr_block": NaN}}}}',
        json.dumps({"paths": PATHS, "changes": {"aws_ec2_transit_gateway_route.acquired": {"values": {"rule_no": 1}}}}).replace('"rule_no": 1', '"rule_no": 1e999').encode(),
        b"x" * (MAX_BYTES + 1),
    ],
)  # fmt: skip
def test_bad_input_gets_a_sentence_not_a_crash(body):
    r = web.post("/api/check", content=body)
    assert r.status_code in (200, 422)
    if r.status_code == 422:
        assert len(r.json()["error"]) > 20


def test_a_mistyped_range_in_an_edit_is_refused_by_name():
    route = "aws_ec2_transit_gateway_route.acquired"
    for bad in (5, "10.60.96.0/42", "10.60.96"):
        r = ask(changes={route: {"values": {"destination_cidr_block": bad}}})
        assert r.status_code == 422 and "destination_cidr_block" in r.json()["error"]


def test_visitors_do_not_see_each_other():
    fixed = ask().json()["ways"]["repair"]["changes"]
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(lambda i: ask(changes=fixed if i % 2 else {}).json()["decision"], range(12)))
    assert got == ["stop", "go"] * 6


def test_an_unknown_address_leads_back_to_the_page():
    r = web.get("/foo", headers={"accept": "text/html"})
    assert r.status_code == 404 and '<a href="/">' in r.text
    assert web.get("/api/foo").json() == {"error": "There is nothing at this address."}
