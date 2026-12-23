from fastapi.testclient import TestClient

from citecheck import check, draft, evals, ingest
from citecheck.api import PLANTED, PLANTED_QUESTION, app, index

client = TestClient(app)


def test_ingest_holds_duplicates_scans_and_undated_and_applies_repeals():
    rows = {r["file"]: r for r in client.post("/api/ingest").json()["files"]}
    assert rows["ke-rent-gazette-reprint.txt"]["status"] == "duplicate"
    assert "unreadable" in rows["zm-scan.txt"]["detail"]
    assert rows["mw-undated.txt"]["status"] == "held for review"
    passages = ingest.load(True)[0]
    assert passages["KE Tenancy Act 2019 s.12"].repealed_by == "KE Tenancy Amendment 2026"


def test_answer_changes_after_this_weeks_filings():
    q = PLANTED_QUESTION
    assert index(False).search(q)[0]["id"] == "KE Tenancy Act 2019 s.12"
    assert index(True).search(q)[0]["id"] == "KE Tenancy Amendment 2026 s.3"


def test_planted_draft_flags_five_of_six():
    result = check.check(PLANTED, index(True).passages, PLANTED_QUESTION)
    assert [c["ok"] for c in result] == [False, False, False, False, False, True]


def test_model_output_is_mapped_to_sources_and_checked():
    hits = index(True).search(PLANTED_QUESTION)
    out = draft.draft("q", hits, chat=lambda *_: ("Notice is 90 days. [1] Also this. [9]", "stub"))
    result = check.check(out["text"], index(True).passages)
    assert result[0]["problem"].startswith("Figure not in the source")
    assert result[1]["problem"].startswith("Cited source does not exist")


def test_fallback_when_model_fails():
    def down(*_):
        raise OSError

    out = draft.draft("q", index(True).search(PLANTED_QUESTION), chat=down)
    assert "no model" in out["source"]


def test_evaluation_gate():
    r = evals.report(index(True))
    assert r["release"], r["gate"]
    assert all(gold in index(True).passages for _, gold in evals.QUESTIONS)


def test_load_test_counts():
    d = client.post("/api/load-test").json()
    assert d["added"] + d["duplicate"] + d["held for review"] == d["files"] == 3000
    assert d["duplicate"] > 0 and d["held for review"] > 0
