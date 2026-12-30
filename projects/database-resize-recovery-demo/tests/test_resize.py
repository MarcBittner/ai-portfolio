from fastapi.testclient import TestClient

from resize.api import app

client = TestClient(app)


def run(**body):
    return client.post("/api/run", json=body).json()


def test_with_every_safeguard_no_failure_at_any_step_hurts_the_customer():
    result = client.post("/api/drill", json={}).json()
    assert [c for c in result["cases"] if not c["safe"]] == []
    assert result["total"] == 18


def test_lost_reply_without_idempotency_key_leaves_a_second_database_running():
    result = run(fail_step="provision", failure="lost_reply", guards={"idempotency": False})
    assert not result["safe"]
    assert "db-new-1" in " ".join(result["problems"])


def test_writes_made_during_an_unfenced_copy_are_reported_lost():
    result = run(guards={"fence": False})
    assert result["accepted"] - result["serving"] == 5
    assert not result["safe"]


def test_disk_full_rolls_back_to_the_old_database_and_without_rollback_stays_half_done():
    good = run(fail_step="restore", failure="disk_full")
    assert (good["state"], good["endpoint"]) == ("rolled back", "db-old")
    assert [d["name"] for d in good["databases"]] == ["db-old"]
    assert good["serving"] == good["accepted"]
    assert run(fail_step="restore", failure="disk_full", guards={"rollback": False})["state"] == "stuck half-way"


def test_after_cutover_a_failure_goes_forward_so_no_write_is_lost():
    result = run(fail_step="retire", failure="disk_full")
    assert (result["state"], result["safe"]) == ("done, cleanup open", True)
    assert result["endpoint"] == "db-new-1"


def test_retries_are_what_let_a_lost_reply_still_finish_the_resize():
    assert run(fail_step="restore", failure="lost_reply")["state"] == "done"
    assert run(fail_step="restore", failure="lost_reply", guards={"retries": False})["state"] == "rolled back"
