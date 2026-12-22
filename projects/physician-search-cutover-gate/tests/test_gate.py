import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from cutover.api import app
from cutover.data import SAVED_SEARCHES
from cutover.gate import RULES, concatenated_params, review
from cutover.search import connect, procedure_text

client = TestClient(app)


@pytest.fixture(scope="module")
def db():
    return connect()


def rules_of(result):
    return [f["rule"] for f in result["findings"]]


def test_straight_port_matches_old_page_but_breaks_contact_rule(db):
    result = review(db, "draft1")
    assert all(not s["differences"] for s in result["searches"])
    assert rules_of(result) == ["R1"] and result["status"] == "Blocked"


def test_tidied_draft_loses_physicians_for_both_reasons(db):
    result = review(db, "draft2")
    assert rules_of(result) == ["R3"]
    reasons = " ".join(d["why"] for s in result["searches"] for d in s["differences"])
    assert "licences only" in reasons and "the year asked for" in reasons
    assert "No rule explains" not in reasons


def test_caller_sorting_is_blocked_for_concatenation_only(db):
    assert concatenated_params(procedure_text("draft3")) == ["@sort"]
    assert rules_of(review(db, "draft3")) == ["R2"]
    for clean in ("draft1", "draft2", "draft4"):
        assert concatenated_params(procedure_text(clean)) == []


def test_good_draft_waits_for_a_person(db):
    assert review(db, "draft4")["status"] == "Needs sign-off"
    assert review(db, "draft4", signed_off=True)["status"] == "Ready to cut over"


def test_sign_off_cannot_release_a_blocked_draft(db):
    for draft in ("draft1", "draft2", "draft3"):
        assert review(db, draft, signed_off=True)["status"] == "Blocked"


def test_written_rules_and_checks_are_the_same_list():
    text = (Path(__file__).parents[1] / "src" / "cutover" / "AGENTS.md").read_text()
    assert dict(re.findall(r"^## (R\d) (.+)$", text, re.MULTILINE)) == RULES


def test_every_saved_search_finds_someone(db):
    assert all(s["old"] and s["new"] for s in review(db, "draft4")["searches"])
    assert len(SAVED_SEARCHES) == len(review(db, "draft4")["searches"])


def test_search_endpoint_withholds_and_says_why():
    body = client.get("/api/search", params={"state": "MO"}).json()
    assert body["rows"] and body["withheld"]
    assert body["old_count"] == len(body["rows"]) + len(body["withheld"])
    assert all(w["reason"] for w in body["withheld"])


def test_bad_input():
    assert client.get("/api/review/nope").status_code == 404
    assert client.get("/api/search", params={"available_by": "1 OR 1=1"}).status_code == 422
    assert client.get("/api/search", params={"state": "' OR 1=1 --"}).json()["rows"] == []
