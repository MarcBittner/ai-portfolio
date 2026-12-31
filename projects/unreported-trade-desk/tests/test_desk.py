from fastapi.testclient import TestClient

from tradedesk import pipeline
from tradedesk.api import app


def case(result, record_id):
    return next((c for c in result["cases"] if record_id in [r["id"] for r in c["records"]]), None)


def test_unregistered_and_underreporting_businesses_are_raised_with_their_rows():
    result = pipeline.run()
    candle = case(result, "T-1001")
    assert candle["observed"] == 152800 and candle["reported"] == 48000
    assert [r["id"] for r in candle["records"]] == ["T-1001", "L-31", "M-1", "M-2"]
    assert case(result, "D-4")["registered"] is False
    assert case(result, "T-1002") is None


def test_a_person_saying_same_removes_a_false_case_and_merges_two_cases():
    assert case(pipeline.run(), "M-6")["registered"] is False
    merged = pipeline.run({"M-6|T-1007": "same", "D-2|L-34": "same"})
    assert case(merged, "M-6") is None
    assert case(merged, "D-2")["observed"] == 146400 + 73500


def test_saying_different_holds_against_a_third_record():
    result = pipeline.run({"M-1|T-1001": "different"})
    shop = case(result, "M-1")
    assert [r["id"] for r in shop["records"]] == ["M-1", "M-2"]
    assert shop["registered"] is False


def test_bad_rows_are_rejected_and_added_rows_are_matched():
    extra = "M-20,Lantern Noodles,,418 Lantern Street,555-207-3000,,800,30\nM-21,Stall,,,,,many,12"
    result = pipeline.run(extra_csv=extra)
    assert {r["id"] for r in result["rejected"]} == {"M-8", "D-5", "M-21"}
    assert case(result, "M-20")["observed"] == 109200 + 24000


def test_api_runs_and_refuses_an_unknown_decision():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/api/run", json={}).json()["cases"]
    assert client.post("/api/run", json={"decisions": {"a|b": "maybe"}}).status_code == 422
