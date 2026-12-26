import os
import tempfile
from datetime import date

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("DENIAL_DB", os.path.join(tempfile.mkdtemp(prefix="denial-test-"), "t.sqlite3"))

from denialplanner import store
from denialplanner.api import app, example_claim

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    store.reset()


def board(**params):
    response = client.get("/api/board", params=params)
    assert response.status_code == 200
    return response.json()


def find(number_or_name):
    data = board(q=number_or_name)
    return data["rows"][0]


def test_health_counts_the_claims_in_the_database():
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["claims"] > 200


def test_the_board_sorts_closing_appeal_windows_above_everything_else():
    data = board(hours=6)
    assert data["rows"][0]["bucket"] == "deadline"
    assert data["open_claims"] == sum(b["claims"] for b in data["buckets"].values())
    assert data["plan"]["claims_selected"] > 0
    assert data["plan"]["minutes_used"] <= 6 * 60


def test_fewer_hours_only_shorten_the_same_plan():
    long_day = board(hours=8)["plan"]["claim_ids"]
    short_day = board(hours=1)["plan"]["claim_ids"]
    assert long_day[:len(short_day)] == short_day
    assert len(short_day) < len(long_day)


def test_a_cheaper_biller_makes_small_claims_worth_working():
    dear = board(rate_cents=12000)["buckets"]
    cheap = board(rate_cents=1500)["buckets"]
    assert cheap["workable"]["claims"] > dear["workable"]["claims"]
    assert cheap.get("negative", {"claims": 0})["claims"] < dear["negative"]["claims"]


def test_the_rate_and_the_hours_are_bounded():
    assert client.get("/api/board", params={"rate_cents": 1}).status_code == 422
    assert client.get("/api/board", params={"hours": 99}).status_code == 422
    assert client.get("/api/board", params={"hours": -1}).status_code == 422


def test_a_claim_filed_under_another_persons_coverage_cannot_be_resubmitted():
    row = find("C49202")
    detail = client.get(f"/api/claims/{row['id']}").json()
    identity = next(f for f in detail["findings"] if f["code"] == "COVERAGE_IDENTITY")
    assert identity["severity"] == "error"
    held = client.post(f"/api/claims/{row['id']}/resubmit")
    assert held.status_code == 409 and "COVERAGE_IDENTITY" in held.json()["detail"]

    others = [c for c in detail["coverages"] if c["id"] != detail["coverage"]["id"]]
    assert others, "the patient has coverage of their own to move to"
    moved = client.post(f"/api/claims/{row['id']}/coverage", json={"coverage_id": others[0]["id"]})
    assert moved.status_code == 200
    assert not [f for f in moved.json()["findings"] if f["code"] == "COVERAGE_IDENTITY"]
    assert client.post(f"/api/claims/{row['id']}/resubmit").status_code == 200
    assert client.post(f"/api/claims/{row['id']}/resubmit").status_code == 409


def test_coverage_of_another_patient_is_refused():
    row = find("C49202")
    mine = {c["id"] for c in client.get(f"/api/claims/{row['id']}").json()["coverages"]}
    stranger = next(i for i in range(1, 400) if i not in mine)
    refused = client.post(f"/api/claims/{row['id']}/coverage", json={"coverage_id": stranger})
    assert refused.status_code == 422 and "another patient" in refused.json()["detail"]


def test_an_npi_is_only_accepted_when_its_check_digit_matches():
    row = next(r for r in board()["rows"] if r["first_error"] == "NPI_INVALID")
    bad = client.post(f"/api/claims/{row['id']}/field",
                      json={"field": "rendering_npi", "value": "1234567890"})
    assert bad.status_code == 422 and "check digit" in bad.json()["detail"]
    good = client.post(f"/api/claims/{row['id']}/field",
                       json={"field": "rendering_npi", "value": "1234567893"})
    assert good.status_code == 200
    assert not [f for f in good.json()["findings"] if f["code"] == "NPI_INVALID"]
    assert client.post(f"/api/claims/{row['id']}/field",
                       json={"field": "allowed_cents", "value": "1"}).status_code == 422


def npi_batch(data):
    """The NPI batch that also holds the two claims filed under another person's coverage."""
    return next(b for b in data["batches"]
                if b["fix_class"] == "npi" and b["payer_id"] == 1 and b["rarc"] == "N290")


def test_bulk_work_submits_what_it_can_and_names_every_claim_it_held():
    batch = npi_batch(board())
    body = {"payer_id": batch["payer_id"], "carc": batch["carc"], "rarc": batch["rarc"]}
    result = client.post("/api/batches/work", json=body, headers={"Idempotency-Key": "k1"})
    assert result.status_code == 200
    out = result.json()
    assert out["applied_count"] > 0 and out["held_count"] == batch["blocked"]
    assert out["applied_count"] + out["held_count"] == batch["claims"]
    assert all(h["code"] and h["message"] for h in out["held"])
    assert "COVERAGE_IDENTITY" in {h["code"] for h in out["held"]}
    assert "NPI_INVALID" not in {h["code"] for h in out["held"]}

    submitted = client.get(f"/api/claims/{out['applied'][0]['id']}").json()
    assert submitted["status"] == "resubmitted"
    assert any(a["action"] == "edit" and "provider directory" in a["detail"]
               for a in submitted["audit"])
    still_open = client.get(f"/api/claims/{out['held'][0]['id']}").json()
    assert still_open["status"] == "open" and still_open["blocking"] > 0


def test_the_same_idempotency_key_never_submits_twice():
    batch = npi_batch(board())
    body = {"payer_id": batch["payer_id"], "carc": batch["carc"], "rarc": batch["rarc"]}
    first = client.post("/api/batches/work", json=body, headers={"Idempotency-Key": "same"}).json()
    again = client.post("/api/batches/work", json=body, headers={"Idempotency-Key": "same"}).json()
    assert again["replayed"] is True
    assert again["applied"] == first["applied"] and again["held"] == first["held"]
    assert client.post("/api/batches/work", json=body).status_code == 422
    after = client.post("/api/batches/work", json=body, headers={"Idempotency-Key": "next"}).json()
    assert after["applied_count"] == 0 and after["held_count"] == first["held_count"]


def test_a_corrected_claim_goes_out_when_the_batch_is_worked_again():
    """The batch keeps its row while it holds claims, so a later press is a new attempt.

    It must carry a key of its own: under the key of the first attempt the server replays
    that answer and the corrected claim never goes out.
    """
    batch = npi_batch(board())
    body = {"payer_id": batch["payer_id"], "carc": batch["carc"], "rarc": batch["rarc"]}
    first = client.post("/api/batches/work", json=body, headers={"Idempotency-Key": "try-1"}).json()
    stuck = next(h for h in first["held"] if h["code"] == "COVERAGE_IDENTITY")

    detail = client.get(f"/api/claims/{stuck['id']}").json()
    other = next(c for c in detail["coverages"] if c["id"] != detail["coverage"]["id"])
    assert client.post(f"/api/claims/{stuck['id']}/coverage",
                       json={"coverage_id": other["id"]}).status_code == 200

    replayed = client.post("/api/batches/work", json=body, headers={"Idempotency-Key": "try-1"}).json()
    assert replayed["replayed"] is True
    assert client.get(f"/api/claims/{stuck['id']}").json()["status"] == "open"

    again = client.post("/api/batches/work", json=body, headers={"Idempotency-Key": "try-2"}).json()
    assert again["replayed"] is False
    assert [a["id"] for a in again["applied"]] == [stuck["id"]]
    assert again["held_count"] == first["held_count"] - 1
    assert client.get(f"/api/claims/{stuck['id']}").json()["status"] == "resubmitted"


def test_a_fix_that_changes_who_the_patient_is_is_never_applied_in_bulk():
    row = find("C49202")
    detail = client.get(f"/api/claims/{row['id']}").json()
    refused = client.post("/api/batches/work",
                          json={"payer_id": detail["payer_id"], "carc": detail["carc"],
                                "rarc": detail["rarc"]},
                          headers={"Idempotency-Key": "coverage-bulk"})
    assert refused.status_code == 422 and "never applied in bulk" in refused.json()["detail"]


def test_writing_a_claim_off_closes_it_with_the_reason():
    row = board()["rows"][0]
    assert client.post(f"/api/claims/{row['id']}/write-off", json={"reason": "x"}).status_code == 422
    done = client.post(f"/api/claims/{row['id']}/write-off",
                       json={"reason": "Patient moved, no forwarding payer"})
    assert done.status_code == 200
    assert client.get(f"/api/claims/{row['id']}").json()["status"] == "written_off"
    assert client.post(f"/api/claims/{row['id']}/write-off",
                       json={"reason": "again"}).status_code == 409


def test_unknown_claims_answer_404():
    assert client.get("/api/claims/999999").status_code == 404
    assert client.post("/api/claims/999999/resubmit").status_code == 404
    assert client.post("/api/claims/999999/triage").status_code == 404


def test_the_plan_export_is_never_cached_and_lists_the_plan_in_order():
    response = client.get("/api/plan/export", params={"hours": 2})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "private, no-store"
    assert "filename=" in response.headers["content-disposition"]
    lines = response.text.strip().split("\r\n")
    plan = board(hours=2)["plan"]
    assert len(lines) == plan["claims_selected"] + 1
    assert lines[0].startswith("order,claim_number,patient")
    assert lines[1].split(",")[0] == "1"


def test_triage_answers_from_the_code_table_when_the_gateway_is_dead(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9/dead")
    row = next(r for r in board()["rows"] if r["errors"] > 0)
    out = client.post(f"/api/claims/{row['id']}/triage")
    assert out.status_code == 200
    body = out.json()
    assert body["source"] == "Reason code table (no model)"
    assert "did not answer" in body["checked"] and body["fix_class"]


def test_triage_uses_a_model_answer_the_claim_supports(monkeypatch):
    def fake(system, prompt, visitor):
        assert "RENDERING PROVIDER IDENTIFIER" in prompt
        return {"fix_class": "npi", "field": "rendering_npi", "why": "the remark names the NPI"}, "fake model"

    monkeypatch.setattr("denialplanner.ai.gateway", fake)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9/dead")
    row = find("C49201")
    body = client.post(f"/api/claims/{row['id']}/triage").json()
    assert body["accepted"] is True and body["source"] == "fake model"
    assert body["fix_class"] == "npi"
    assert client.get(f"/api/claims/{row['id']}").json()["reason_key"] == "CO-16"


PASTE = example_claim(date.today())


def test_a_pasted_claim_is_scrubbed_scored_and_placed_in_todays_order():
    out = client.post("/api/check", json=PASTE)
    assert out.status_code == 200
    body = out.json()
    assert [f["code"] for f in body["findings"]] == ["NPI_INVALID"]
    assert body["score"]["minutes"] == 4 and body["score"]["fix_class"] == "npi"
    assert body["score"]["expected_cents"] == round(21400 * 43 / 48 - 4 / 60 * 5200)
    assert 1 <= body["rank"] <= body["of"]


def test_a_pasted_claim_the_practice_cannot_price_is_refused_with_the_reason():
    assert client.post("/api/check", json={}).status_code == 422
    bad_payer = client.post("/api/check", json={**PASTE, "payer_id": 77})
    assert bad_payer.status_code == 422 and "payer_id 77" in bad_payer.json()["detail"]
    bad_code = client.post("/api/check", json={**PASTE, "carc": "CO-999", "rarc": ""})
    assert bad_code.status_code == 422 and "CO-16" in bad_code.json()["detail"]
    no_lines = client.post("/api/check", json={**PASTE, "lines": []})
    assert no_lines.status_code == 422 and "lines" in no_lines.json()["detail"]
    bad_date = client.post("/api/check", json={**PASTE, "dos": "the second of April"})
    assert bad_date.status_code == 422 and "dos" in bad_date.json()["detail"]


def test_a_pasted_claim_on_someone_elses_coverage_is_flagged_like_any_other():
    paste = {**PASTE, "rendering_npi": "1234567893",
             "coverage": {**PASTE["coverage"], "subscriber_name": "Tobias Varga",
                          "subscriber_dob": "1961-07-30"}}
    body = client.post("/api/check", json=paste).json()
    assert [f["code"] for f in body["findings"]] == ["COVERAGE_IDENTITY"]
    assert "Tobias Varga born 1961-07-30" in body["findings"][0]["message"]


def test_a_very_long_pasted_value_is_refused_rather_than_stored():
    body = {**PASTE, "patient": {"name": "x" * 500, "dob": "1988-02-09"}}
    assert client.post("/api/check", json=body).status_code == 422
    assert client.post("/api/check", json={**PASTE, "lines": PASTE["lines"] * 20}).status_code == 422


def test_a_broken_request_body_answers_one_sentence():
    broken = client.post("/api/check", content=b"not json at all",
                         headers={"content-type": "application/json"})
    assert broken.status_code == 422
    assert broken.json()["detail"] == "the request: the body is not valid JSON"
    missing = client.post("/api/claims/1/coverage", json={})
    assert missing.status_code == 422 and missing.json()["detail"] == "coverage_id: Field required"


def test_the_board_marks_a_claim_whose_reason_code_disagrees_with_its_edits():
    row = find("C49201")
    assert row["carc"] == "CO-16" and row["rarc"] == ""
    assert row["fix_class"] == "coverage" and row["edit_classes"] == ["npi"]
    assert row["fix_matches_edits"] is False
    matching = next(r for r in board()["rows"] if r["rarc"] == "N290" and r["errors"] == 1)
    assert matching["fix_matches_edits"] is True
