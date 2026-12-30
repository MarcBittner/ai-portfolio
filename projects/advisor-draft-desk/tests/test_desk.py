from fastapi.testclient import TestClient

from draftdesk import checks, writer
from draftdesk.api import app
from draftdesk.data import ADVISORS, DRAFTS

client = TestClient(app)


def post(path, **body):
    return client.post(path, json=body)


def fixed(advisor, draft):
    for _ in range(20):
        open_fixes = [f for f in checks.review(advisor, draft) if f["fix"]]
        if not open_fixes:
            return draft
        draft = checks.apply_fix(draft, open_fixes[0])
    raise AssertionError("fixes do not settle")


def test_bad_draft_cannot_be_published():
    d = DRAFTS["A"]["rowan"]
    r = post("/api/publish", advisor="rowan", draft=d, approver="Sam", reviewed=checks.fingerprint("rowan", d))
    assert r.status_code == 409 and "blocking" in r.json()["reasons"][0]
    assert {f["rule"] for f in checks.review("rowan", d)} >= {
        "credential", "expertise", "price", "expired", "promise", "review", "disclosure", "alt"}


def test_every_fix_leads_to_a_page_that_publishes():
    for advisor in ADVISORS:
        d = fixed(advisor, DRAFTS["A"][advisor])
        assert checks.review(advisor, d) == [] and d["headline"] and d["about"]
        r = post("/api/publish", advisor=advisor, draft=d, approver="Sam", reviewed=checks.fingerprint(advisor, d))
        assert r.status_code == 200 and r.json()["published"]


def test_edit_after_review_voids_the_approval():
    d = DRAFTS["B"]["rowan"]
    seen = checks.fingerprint("rowan", d)
    r = post("/api/publish", advisor="rowan", draft={**d, "about": "I plan trips."}, approver="Sam", reviewed=seen)
    assert r.status_code == 409 and "changed" in r.json()["reasons"][0]


def test_warning_needs_a_written_reason():
    d = DRAFTS["B"]["dele"]
    [warn] = checks.review("dele", d)
    body = {"advisor": "dele", "draft": d, "approver": "Sam", "reviewed": checks.fingerprint("dele", d)}
    assert post("/api/publish", **body).status_code == 409
    r = post("/api/publish", **body, waivers={warn["key"]: "Fixed total for two, agreed"})
    assert r.json()["waived"][0]["reason"].startswith("Fixed total")


def test_scorecard_holds_the_selling_prompt():
    s = client.get("/api/scorecard").json()["versions"]
    assert not s["A"]["release"] and s["B"]["release"] and s["B"]["blocked"] == 0


def test_model_output_is_judged_and_failure_is_labelled():
    good = '{"headline":"x","about":"Lowest price.","trips":"","reviews":"","footer":""}'
    d, source, _ = writer.live("mika", chat=lambda *_: (good, "a model"))
    assert "a model" in source and "promise" in {f["rule"] for f in checks.review("mika", d)}
    d, source, note = writer.live("mika", chat=lambda *_: ("no json", "a model"))
    assert source == "Scripted draft" and note


def test_wrong_input_names_the_field():
    r = post("/api/check", advisor="rowan", draft={"about": "x" * 1501})
    assert r.status_code == 422 and r.json()["error"].startswith("draft.about")


def test_lists_from_a_model_become_readable_text():
    odd = '{"headline":"x","about":"y","trips":[{"trip":"A","price":"A from $10 per person"}],"reviews":["\\"q\\""],"footer":""}'
    d, _, _ = writer.live("dele", chat=lambda *_: (odd, "a model"))
    assert d["trips"] == "A from $10 per person" and d["reviews"] == '"q"'


def test_blank_page_is_blocked():
    d = {**DRAFTS["B"]["rowan"], "headline": "", "about": " "}
    assert [f["rule"] for f in checks.review("rowan", d)] == ["empty", "empty"]
