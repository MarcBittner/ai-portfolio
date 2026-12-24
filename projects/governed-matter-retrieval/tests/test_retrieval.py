import pytest
from fastapi.testclient import TestClient

from matter_retrieval import access, audit, evaluate, grounding
from matter_retrieval.api import app
from matter_retrieval.chunking import chunk
from matter_retrieval.index import MODES, index
from matter_retrieval.redact import count_pii, redact

client = TestClient(app)


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("role", list(access.ROLES))
def test_no_role_is_given_a_document_it_may_not_read(role, mode):
    for q in ["privileged exposure from the shipment", "Aster Valve Works seal dispute", "Why did it leak?"]:
        for p in index().search(q, role, mode, 20)["passages"]:
            assert access.may_see(role, p)
            assert p["matter_id"] == "HV-102"


def test_privilege_wall_changes_the_answer():
    q = "What exposure did counsel see in the Northfield shipment?"
    attorney = [p["doc_id"] for p in index().search(q, "review_attorney")["passages"]]
    reviewer = [p["doc_id"] for p in index().search(q, "contract_reviewer")["passages"]]
    assert "MEM-007" in attorney and "MEM-007" not in reviewer


def test_contract_quarantines_bad_rows_and_they_are_not_indexed():
    reasons = {q["doc_id"]: " ".join(q["reasons"]) for q in index().quarantine}
    assert set(reasons) == {"BAD-020", "BAD-021", "BAD-022"}
    assert "custodian" in reasons["BAD-020"] and "ISO" in reasons["BAD-021"]
    assert "ENG-001" in reasons["BAD-022"]
    assert not {d["doc_id"] for d in index().documents()} & set(reasons)


def test_identifiers_are_redacted_before_indexing():
    assert sum(count_pii(t) for t in index().chunk_texts()) == 0
    assert set(index().redactions["HR-015"]) == {"EMAIL", "PHONE", "DOB", "SSN", "CARD"}
    assert redact("order 1234567890123 shipped")[1] == []


def test_late_delivery_supersedes_the_old_bulletin():
    q = "Which serial numbers need the retrofit?"
    before = index("before_delivery").search(q, "review_attorney")["passages"]
    after = index("after_delivery").search(q, "review_attorney")["passages"]
    old = next(p for p in before if p["doc_id"] == "ENG-024")
    assert old["stale"]
    ids = [p["doc_id"] for p in after]
    assert "ENG-023" in ids and "ENG-024" not in ids


def test_release_gate_passes():
    report = evaluate.report()
    assert report["passed"], report["gates"]


def test_draft_checker_flags_invented_figures_and_missing_citations():
    docs = {d["doc_id"]: d for d in index().documents()}
    out = grounding.check(
        "Compression set measured 41 percent. [QA-002] Compression set measured 57 percent. [QA-002] "
        "Northfield accepted the delay.",
        docs,
    )
    assert [bool(s["problems"]) for s in out["sentences"]] == [False, True, True]


def test_draft_checker_does_not_reveal_unreadable_sources():
    r = client.post("/api/check", json={"draft": "Exposure follows. [MEM-007]", "role": "outside_expert"})
    assert r.json()["sentences"][0]["problems"] == ["MEM-007 is not available to this role"]


def test_audit_chain_detects_an_edit():
    headers = {"X-Session": "test-audit"}
    for q in ["Why did the O-ring crack?", "Who objected to shipping?"]:
        client.post("/api/ask", json={"question": q}, headers=headers)
    log = client.get("/api/audit", headers=headers).json()
    assert log["broken_at"] is None and len(log["entries"]) == 2
    assert client.post("/api/audit/tamper", headers=headers).json()["broken_at"] == 1
    assert audit.verify(audit.entries("test-audit")) is None


def test_api_answers_are_not_shared_cached_and_page_loads():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Governed matter retrieval" in client.get("/").text
    assert client.get("/api/sources").headers["cache-control"] == "private, no-store"


def test_fixed_chunks_overlap():
    words = " ".join(str(i) for i in range(70))
    parts = chunk(words, "fixed")
    assert parts[1].split()[0] == "22" and parts[-1].split()[-1] == "69"
