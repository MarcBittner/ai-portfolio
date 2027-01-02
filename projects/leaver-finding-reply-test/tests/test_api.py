import csv
import hashlib
import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from replytest import damage, engine, practice, records, sheet
from replytest.main import app

client = TestClient(app)


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("reply,rating", [("A", "High"), ("B", "Medium"), ("C", "High")])
def test_committee_page_follows_the_run(reply, rating):
    data = client.get("/api/test", params={"reply": reply}).json()
    page = data["page"]
    assert page["rating"] == rating and data["decision"].startswith(rating)
    assert [o["who"] for o in page["owners"]] == ["Head of HR operations", "Head of vendor management"]
    assert len({o["by"] for o in page["owners"]}) == 2
    assert "224 leavers" in page["scope"]
    assert "None" not in str(data) and "null" not in str(data)


def test_unknown_reply_is_refused():
    assert client.get("/api/test", params={"reply": "D"}).status_code == 422


def test_working_paper_lets_somebody_else_repeat_the_test():
    body = client.get("/api/paper", params={"reply": "A"}).content
    assert body == client.get("/api/paper", params={"reply": "A"}).content
    archive = zipfile.ZipFile(io.BytesIO(body))
    rows = list(csv.DictReader(io.StringIO(archive.read("leavers.csv").decode())))
    assert len({r["worker_no"] for r in rows}) == 224
    assert {r["name"] for r in rows if r["result"] == "outlived the rule"} == {"Petra Lindqvist", "Owen Tadesse"}
    sources = list(csv.DictReader(io.StringIO(archive.read("sources.csv").decode())))
    for source in sources:
        assert hashlib.sha256(archive.read("sources/" + source["file"])).hexdigest() == source["sha256"]
    again = {s["file"]: archive.read("sources/" + s["file"]).decode() for s in sources}
    assert engine.run(again, "A")["decision"] == engine.run(engine.sample(), "A")["decision"]
    assert "accounts_today.csv" not in again


def test_the_list_is_checked_before_anybody_is_tested():
    tables, problems = records.load(engine.sample())
    assert not problems
    joined = engine.join_counts(tables)
    assert joined["only_on_one"] == {"HR list": 4, "contractor list": 7, "company sign-in": 0}
    assert len(engine.leavers(tables)) == 224


def test_practice_and_damaged_figures():
    assert practice.run()["counts"] == {"right": 69, "too mild": 0, "too harsh": 0, "cannot say": 3}
    assert [d["set"] for d in damage.noticed() if not d["noticed"]] == [
        "One leaver deleted from every list, row counts changed to match", "A last day typed two months late"]


def test_page_text_has_no_empty_values():
    for name, files in damage.all_sets():
        for reply in "ABC":
            result = engine.run(files, reply)
            holidays = {row["date"] for row in records.load(files)[0]["holidays.csv"]}
            text = str(sheet.build(result, holidays)) + result["decision"]
            assert "None" not in text, (name, reply)
