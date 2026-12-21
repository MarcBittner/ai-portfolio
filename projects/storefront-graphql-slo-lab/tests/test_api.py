import json

import pytest

from storefront_gql import builder, flags
from storefront_gql.app import create_app


def model(reply):
    def call(text, visitor=""):
        if isinstance(reply, Exception):
            raise reply
        return reply, "model (test)"
    return call


@pytest.fixture
def client():
    return create_app(caller=model('{"items":[{"sku":"sku-faucet","qty":1},{"sku":"sku-bogus","qty":3}]}')).test_client()


def gql(c, query, user="u-ana"):
    return c.post("/graphql", json={"query": query}, headers={"x-user": user}).get_json()


def fault(c, service, mode):
    return c.post("/api/fault", json={"service": service, "mode": mode})


DESK = 'query { returnsDesk(orderId: "ord-1001") { status lines { name returnable returnNote inStock } } }'


def test_aggregates_four_upstreams(client):
    b = gql(client, DESK)
    assert b["data"]["returnsDesk"]["lines"][0]["returnable"] is True
    assert b["data"]["returnsDesk"]["lines"][0]["inStock"] == 120
    assert b["extensions"]["degraded"] == []


def test_noncritical_failure_degrades_fields(client):
    fault(client, "inventory", "down")
    b = gql(client, DESK)
    assert "errors" not in b and b["data"]["returnsDesk"]["lines"][0]["inStock"] is None
    assert b["extensions"]["degraded"] == ["inventory: connection refused"]


def test_critical_failure_fails_request_and_breaker_opens(client):
    fault(client, "orders", "down")
    for _ in range(6):
        b = gql(client, DESK)
    assert b["errors"][0]["code"] == "UPSTREAM_UNAVAILABLE"
    assert any(u["breaker"] == "open" for u in client.get("/api/state").get_json()["upstreams"] if u["name"] == "orders")
    assert "circuit open" in b["extensions"]["degraded"][0]


def test_slow_upstream_times_out(client):
    fault(client, "catalog", "slow")
    assert gql(client, DESK)["extensions"]["degraded"] == ["catalog: timeout"]


def test_return_rules_and_fail_closed(client):
    q = 'mutation { startReturn(orderId: "%s", lineId: "l1", reason: "wrong size") { ticketId status } }'
    assert gql(client, q % "ord-1001")["data"]["startReturn"]["ticketId"].startswith("ret-")
    assert "30-day" in gql(client, q % "ord-1002")["errors"][0]["message"]
    fault(client, "returns-policy", "down")
    assert gql(client, q % "ord-1001")["errors"][0]["code"] == "UPSTREAM_UNAVAILABLE"


def test_modify_checks_stock_and_status(client):
    q = 'mutation { modifyOrder(orderId: "%s", lineId: "l1", quantity: %d) { quantity inStock } }'
    assert gql(client, q % ("ord-1003", 2))["data"]["modifyOrder"]["quantity"] == 2
    assert "shipped" in gql(client, q % ("ord-1001", 2))["errors"][0]["message"]
    assert "1 to 18" in gql(client, q % ("ord-1003", 99))["errors"][0]["message"]
    fault(client, "inventory", "down")
    assert gql(client, q % ("ord-1003", 2))["errors"][0]["code"] == "UPSTREAM_UNAVAILABLE"


def test_client_errors_do_not_spend_budget(client):
    gql(client, 'query { returnsDesk(orderId: "nope") { status } }')
    assert client.get("/api/state").get_json()["slo"]["failed"] == 0


def test_rollout_bucket_is_stable_and_proportional():
    users = [f"u{i}" for i in range(1000)]
    f = flags.Flags()
    f.set("genai_list_builder", percent=30)
    on = sum(f.enabled("genai_list_builder", u) for u in users)
    assert 230 < on < 370 and on == sum(f.enabled("genai_list_builder", u) for u in users)
    f.set("genai_list_builder", killed=True)
    assert not any(f.enabled("genai_list_builder", u) for u in users)


def test_list_builder_validates_model_and_labels_source(client):
    client.post("/api/flag", json={"flag": "genai_list_builder", "percent": 100})
    b = gql(client, 'mutation { buildList(userId: "u-ana", prompt: "new kitchen faucet") { source items { sku quantity } } }')
    assert b["data"]["buildList"]["source"] == "model (test)"
    assert [i["sku"] for i in b["data"]["buildList"]["items"]] == ["sku-faucet"]


def test_list_builder_falls_back_and_respects_rollout():
    c = create_app(caller=model(OSError("down"))).test_client()
    c.post("/api/flag", json={"flag": "genai_list_builder", "percent": 100})
    b = gql(c, 'mutation { buildList(userId: "u-ana", prompt: "build a deck") { source items { sku } } }')
    assert "model unavailable" in b["data"]["buildList"]["source"] and len(b["data"]["buildList"]["items"]) == 5
    c.post("/api/flag", json={"flag": "genai_list_builder", "percent": 0})
    assert "not rolled out" in gql(c, 'mutation { buildList(userId: "u-ana", prompt: "paint a bedroom") { source } }')["data"]["buildList"]["source"]
    assert len(gql(c, 'query { lists(userId: "u-ana") { items { name } } }')["data"]["lists"]) == 3


def test_builder_rules_and_validation():
    assert builder.rule_list("something unrelated") == []
    assert builder.valid({"items": [{"sku": "sku-tape", "qty": 999}]}) == [{"sku": "sku-tape", "qty": 50}]
    assert builder.extract("sure! not json") is None


def test_pro_dashboard_flag_gates_v2(client):
    q = 'query { proDashboard(accountId: "pro-77") { company creditAvailable openQuotes } }'
    assert gql(client, q)["data"]["proDashboard"]["creditAvailable"] == 16879.45
    client.post("/api/flag", json={"flag": "pro_dashboard_v2", "killed": True})
    assert gql(client, q)["data"]["proDashboard"]["creditAvailable"] is None


@pytest.mark.parametrize("name", ["inventory-down", "orders-down", "catalog-slow", "policy-flaky"])
def test_experiments_meet_their_expectation(client, name):
    b = client.post("/api/experiment", json={"name": name}).get_json()
    assert b["passed"], json.dumps(b["result"])
    assert all(u["mode"] == "ok" for u in client.get("/api/state").get_json()["upstreams"])


def test_orders_outage_pages_and_healthy_traffic_does_not(client):
    assert client.post("/api/traffic").get_json()["slo"]["firing"] == []
    b = client.post("/api/experiment", json={"name": "orders-down"}).get_json()
    assert "page: fast burn" in [a["alert"] for a in b["slo"]["alerts"]]
    assert b["slo"]["budget_spent"] > 1
