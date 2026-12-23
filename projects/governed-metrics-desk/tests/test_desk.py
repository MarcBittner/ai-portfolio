import pytest
from fastapi.testclient import TestClient

from metricsdesk import semantic
from metricsdesk.app import app


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    patch = pytest.MonkeyPatch()
    patch.setenv("METRICS_DB", str(tmp_path_factory.mktemp("db") / "warehouse.duckdb"))
    patch.delenv("LLM_GATEWAY_URL", raising=False)
    with TestClient(app) as c:
        yield c
    patch.undo()


@pytest.fixture(autouse=True)
def fresh(client):
    client.post("/api/reset")


def failing(status):
    return {c["test"] for c in status["checks"] if not c["passed"]}


def test_normal_load_publishes(client):
    status = client.get("/api/overview").json()["status"]
    assert status["published"] and failing(status) == set()


@pytest.mark.parametrize("feed, expected", [
    ("late_factory", {"orders_are_fresh"}),
    ("missing_orders", {"order_volume_is_normal", "revenue_is_not_an_outlier"}),
    ("double_load", {"revenue_is_not_an_outlier", "unique_stg_orders_order_id"}),
])
def test_bad_load_is_held_and_reports_do_not_move(client, feed, expected):
    url = "/api/metric?metric=net_revenue&split=channel"
    before = client.get(url).json()["total"]
    status = client.post("/api/load", json={"feed": feed}).json()["status"]
    assert not status["published"]
    assert failing(status) == expected
    assert client.get(url).json()["total"] == before


def test_every_metric_and_split_runs_and_totals_agree(client):
    for metric in semantic.METRICS:
        for split in semantic.SPLITS:
            answer = client.get(f"/api/metric?metric={metric}&split={split}&weeks=13").json()
            assert answer["rows"], (metric, split)
    by_region = client.get("/api/metric?metric=net_revenue&split=region").json()
    assert sum(v for _, v in by_region["rows"]) == pytest.approx(by_region["total"])


def test_bridge_adds_up(client):
    rows = client.get("/api/overview").json()["bridge"]
    assert sum(v for _, v in rows[:-1]) == pytest.approx(rows[-1][1])


def test_late_factory_shows_in_on_time_rate(client):
    answer = client.post("/api/ask", json={"question": "Which factory is shipping late?"}).json()
    assert (answer["metric"], answer["split"]) == ("on_time_ship_rate", "plant")
    assert answer["rows"][0][0] == "Factory 3"


def test_undefined_number_is_refused_and_listed(client):
    answer = client.post("/api/ask", json={"question": "What is our profit margin?"}).json()
    assert not answer["answered"]
    assert client.get("/api/overview").json()["requests"] == ["What is our profit margin?"]


def test_model_cannot_pick_an_undefined_metric(client):
    from metricsdesk.app import warehouse

    bad = semantic.ask(warehouse(), "revenue by region", model=lambda *_: {"metric": "secrets", "split": "region",
                                                                          "weeks": 4})
    assert bad["metric"] == "net_revenue" and bad["read_by"] == "word matching"
    good = semantic.ask(warehouse(), "how are we doing on money", model=lambda *_: {
        "metric": "orders", "split": "channel", "weeks": 13})
    assert good["metric"] == "orders" and good["read_by"] == "a language model"


def test_unknown_values_are_rejected(client):
    assert client.get("/api/metric?metric=x").status_code == 422
    assert client.post("/api/load", json={"feed": "x"}).status_code == 422
