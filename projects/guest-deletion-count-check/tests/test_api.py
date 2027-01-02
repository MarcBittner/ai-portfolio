from fastapi.testclient import TestClient

from guestcheck.api import app


def test_page_run_record_and_refusals():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert "Delete her and check" in client.get("/").text
        start = client.get("/api/start").json()
        assert [r["tickets"] for r in start["rows"]] == [2, 2, 1]
        cut = client.post("/api/run", json={"choice": "cut"}).json()
        again = client.post("/api/run", json={"choice": "delete"}).json()
        assert (cut["found"], again["found"]) == (0, 0)
        assert again["before"] == cut["before"]  # every press starts from the same morning
        assert again["before"]["tickets"] - again["after"]["tickets"] == 4
        assert cut["all"]["misses"] == [] and cut["all"]["person"] == 3 and cut["all"]["moved"] == 0
        record = client.get("/api/record.csv", params={"choice": "cut"})
        assert record.headers["content-type"].startswith("text/csv") and "Velde" not in record.text
        assert client.post("/api/run", json={"choice": "drop table"}).status_code == 422
        assert client.post("/api/run", json={"choice": "cut", "sql": "select 1"}).status_code == 422
        assert client.get("/api/record.csv", params={"choice": "x"}).status_code == 422
