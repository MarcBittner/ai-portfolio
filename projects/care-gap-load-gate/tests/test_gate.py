import pytest
from django.test import Client

from caregap import pipeline
from caregap.models import Batch, CareGap, ClaimLine, CodeMap

pytestmark = pytest.mark.django_db


def snapshot():
    return set(CareGap.objects.values_list("patient_id", "measure", "last_done"))


def failed(batch):
    return {c["key"] for c in batch.checks if not c["passed"]}


def test_normal_file_publishes_and_closes_gaps():
    before = len(snapshot())
    batch = pipeline.receive("clean")
    assert (batch.status, failed(batch)) == ("published", set())
    assert batch.rows_new == 3000 and len(snapshot()) < before


def test_resent_file_changes_nothing():
    pipeline.receive("clean")
    before = snapshot()
    again = pipeline.receive("clean")
    assert (again.status, again.rows_new, again.rows_duplicate) == ("published", 0, 3000)
    assert snapshot() == before


@pytest.mark.parametrize(
    "scenario,check,action",
    [("renamed", "unmapped", "map"), ("truncated", "volume", "resend"), ("reversals", "reversal", "ticket")],
)
def test_bad_file_is_held_and_touches_nothing(scenario, check, action):
    before, lines = snapshot(), ClaimLine.objects.count()
    batch = pipeline.receive(scenario)
    assert batch.status == "held" and check in failed(batch)
    assert [t["action"] for t in batch.triage] == [action]
    assert snapshot() == before and ClaimLine.objects.count() == lines


def test_mapping_the_new_code_replays_and_publishes():
    held = pipeline.receive("renamed")
    assert held.wrongly_listed > 0
    replayed = pipeline.map_code_and_replay(held.id, "HBA1C-POC")
    assert replayed.status == "published" and replayed.rows_new == 3000


def test_only_a_code_in_the_held_file_can_be_mapped():
    held = pipeline.receive("renamed")
    with pytest.raises(Batch.DoesNotExist):
        pipeline.map_code_and_replay(held.id, "MADE-UP")
    assert not CodeMap.objects.filter(source_code="MADE-UP").exists()


def test_incremental_rebuild_matches_full_rebuild():
    pipeline.receive("clean")
    before = snapshot()
    result = pipeline.compare_rebuilds()
    assert result["differences"] == 0 and snapshot() == before


def test_reset_restores_the_seeded_lists():
    before = snapshot()
    pipeline.map_code_and_replay(pipeline.receive("renamed").id, "HBA1C-POC")
    pipeline.reset()
    assert snapshot() == before and Batch.objects.filter(sample_history=False).count() == 0


def test_pages_actions_health_and_metrics():
    client = Client()
    assert client.get("/health").json() == {"ok": True}
    response = client.post("/load/", {"scenario": "truncated"})
    assert response.status_code == 302
    url = response["Location"]
    assert b"request a resend" in client.get(url).content
    assert b"a claim file is held" in client.get("/").content
    assert client.post(url + "resolve/", {"action": "resend"}).status_code == 302
    assert client.post(url + "resolve/", {"action": "resend"}).status_code == 409
    assert client.post("/load/", {"scenario": "nope"}).status_code == 422
    assert client.get("/practice/999999/").status_code == 404
    assert b'caregap_batches{status="rejected"} 1' in client.get("/metrics").content


def test_posts_without_a_csrf_token_are_refused():
    assert Client(enforce_csrf_checks=True).post("/reset/").status_code == 403
