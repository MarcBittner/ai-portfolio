import pytest
import sqlglot
from fastapi.testclient import TestClient

from feeddesk.api import app
from feeddesk.warehouse import SQL_DIR, Desk


def by_id(board):
    return {f["supplier"]: f for f in board["feeds"]}


@pytest.fixture
def client():
    c = TestClient(app)
    c.post("/api/reset")
    return c


def test_morning_states(client):
    feeds = by_id(client.get("/api/board").json())
    assert {s: f["status"] for s, f in feeds.items()} == {
        "paid_search": "loaded", "paid_social": "held", "programmatic": "held",
        "retail_media": "held", "connected_tv": "late", "crm_email": "loaded",
    }
    assert all(f["warehouse_rows"] == 0 for f in feeds.values() if f["status"] != "loaded")
    assert feeds["crm_email"]["cleaned"] > 0


@pytest.mark.parametrize("supplier,fix", [("paid_social", "cents"), ("programmatic", "duplicates"),
                                          ("retail_media", "renamed")])
def test_each_fault_is_named_and_fixable(client, supplier, fix):
    assert by_id(client.get("/api/board").json())[supplier]["suggested_fix"] == fix
    feed = by_id(client.post(f"/api/feeds/{supplier}/fix").json())[supplier]
    assert feed["status"] == "loaded"
    assert all(c["passed"] for c in feed["checks"])
    assert feed["warehouse_rows"] > 0


def test_rerun_does_not_double_count(client):
    before = client.get("/api/board").json()
    after = client.post("/api/feeds/paid_search/rerun").json()
    assert after["clients"] == before["clients"]
    assert by_id(after)["paid_search"]["warehouse_rows"] == by_id(before)["paid_search"]["warehouse_rows"]


def test_late_file(client):
    assert client.get("/api/feeds/connected_tv/note").json()["note"].startswith("Subject: Connected TV")
    assert by_id(client.post("/api/feeds/connected_tv/receive").json())["connected_tv"]["status"] == "loaded"
    assert client.post("/api/feeds/connected_tv/receive").status_code == 409


def test_refusals(client):
    assert client.post("/api/feeds/paid_search/fix").status_code == 409
    assert client.get("/api/feeds/paid_search/note").status_code == 409
    assert client.post("/api/feeds/nope/rerun").status_code == 404


def test_warehouse_sql_is_bigquery():
    for path in SQL_DIR.glob("*.sql"):
        text = path.read_text().replace("{supplier}", "s").replace("{run_date}", "2026-03-16")
        text = text.replace("{expected_rows}", "1").replace("{expected_spend}", "1")
        assert sqlglot.parse(text, read="bigquery"), path.name


def test_reset_is_repeatable():
    first, second = Desk(), Desk()
    assert first.rows("client_totals", run_date="2026-03-16") == second.rows("client_totals", run_date="2026-03-16")
