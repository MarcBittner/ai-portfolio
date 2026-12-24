from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from readmit_tieout.main import app

client = TestClient(app)
SAMPLE = client.get("/api/sample").json()
SQL_FIXES = ["timezone", "dropped", "planned"]


def ask(path, **body):
    return client.post(path, json={"sql": SAMPLE["sql"], "month": "2026-10"} | body)


def test_guided_path_from_wrong_rate_to_release():
    first = ask("/api/reconcile").json()
    assert first["report"]["rate"] > first["clarity"]["rate"]

    sql = ask("/api/fix", causes=["fanout"]).json()["sql"]
    lucky = ask("/api/reconcile", sql=sql).json()
    assert lucky["report"] == lucky["clarity"]
    assert lucky["verdict"]["status"] == "blocked"
    units = {u["unit"]: (u["report"]["rate"], u["clarity"]["rate"]) for u in lucky["units"]}
    assert units["4 NORTH CARDIOLOGY"][0] < 15 < units["4 NORTH CARDIOLOGY"][1]
    assert units["6 WEST ORTHOPEDICS"][0] > 15 > units["6 WEST ORTHOPEDICS"][1]
    refused = ask("/api/release", sql=sql)
    assert refused.status_code == 409 and "luck" in refused.json()["detail"]

    sql = ask("/api/fix", sql=sql, causes=SQL_FIXES).json()["sql"]
    assert {c["id"] for c in ask("/api/reconcile", sql=sql).json()["causes"]} == {"late", "stale", "deleted"}
    left = ask("/api/reconcile", sql=sql, repairs=["replay"]).json()["causes"]
    assert [c["id"] for c in left] == ["deleted"]

    done = ask("/api/release", sql=sql, repairs=["replay", "purge"])
    assert done.status_code == 200
    view, extract, record = (f["text"] for f in done.json()["files"])
    assert "$PERIOD" not in view and "'2026-10-01'::DATE" in view
    assert len(extract.splitlines()) == 1 + first["clarity"]["den"]
    assert f"{first['clarity']['rate']}%" in record


@pytest.mark.parametrize("month", ["2026-08", "2026-09", "2026-10", "2026-11"])
def test_no_month_of_the_sample_leaves_an_unexplained_row(month):
    r = ask("/api/reconcile", month=month).json()
    assert r["causes"] and "unexplained" not in {c["id"] for c in r["causes"]}
    assert r["causes"][-1]["after"] == r["clarity"]


def test_two_visitors_do_not_change_each_other():
    def visit(i):
        repairs = ["replay", "purge"] if i % 2 else []
        return i % 2, {c["id"] for c in ask("/api/reconcile", repairs=repairs).json()["causes"]}

    with ThreadPoolExecutor(8) as pool:
        for repaired, causes in pool.map(visit, range(24)):
            assert ({"late", "stale", "deleted"} & causes == set()) if repaired else ({"late", "deleted"} <= causes)


@pytest.mark.parametrize(
    "body, status",
    [
        ({"sql": "DELETE FROM PAT_ENC_HSP"}, 422),
        ({"month": "2026-07"}, 422),
        ({"month": "nonsense"}, 422),
        ({"window_days": 0}, 422),
        ({"repairs": ["drop"]}, 422),
        ({"sql": "x" * 30_000}, 422),
    ],
)
def test_wrong_input_gets_a_readable_answer(body, status):
    r = ask("/api/reconcile", **body)
    assert r.status_code == status
    assert isinstance(r.json()["detail"], str)


def test_sql_that_is_too_long_gets_a_plain_sentence():
    assert ask("/api/reconcile", sql="x" * 30_000).json()["detail"] == (
        "The report SQL is too long. The limit is 20,000 characters."
    )


def test_fix_on_edited_sql_is_refused():
    r = ask("/api/fix", sql="SELECT 1", causes=["fanout"])
    assert r.status_code == 409


def test_oversized_body_is_refused():
    big = "A\n" + "1\n" * 600_000
    assert client.post("/api/compare", json={"source": big, "report": "A\n1"}).status_code == 413


def test_page_health_and_sample_extracts():
    assert client.get("/health").status_code == 200
    assert "Readmission" in client.get("/").text
    r = client.post("/api/compare", json=SAMPLE["extracts"])
    assert r.status_code == 200 and r.json()["groups"]
