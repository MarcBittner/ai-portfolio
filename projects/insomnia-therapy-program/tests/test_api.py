import json

import pytest

from sleepprogram.program import seed
from sleepprogram.program.models import CheckIn, SleepNight

pytestmark = pytest.mark.django_db

LOG = """mutation LogNight($b: Int!, $a: Int!, $k: String!) {
  logNight(patientId: "1", minutesInBed: $b, minutesAsleep: $a, key: $k) { duplicate } }"""
CHECK = """mutation CheckIn($w: Int!, $k: String!) {
  submitCheckIn(patientId: "1", week: $w, sleep: [1,1,1,1,1,1,1], mood: [2,1], key: $k) {
    duplicate patient { week } } }"""


@pytest.fixture(autouse=True)
def sample():
    seed.reset()


def gql(client, query, name=None, **variables):
    body = {"query": query, "variables": variables, "operationName": name}
    return client.post("/graphql", json.dumps(body), content_type="application/json").json()


def test_a_retried_night_is_saved_once(client):
    before = SleepNight.objects.count()
    first = gql(client, LOG, "LogNight", b=400, a=330, k="retry-key-1")
    again = gql(client, LOG, "LogNight", b=400, a=330, k="retry-key-1")
    assert first["data"]["logNight"]["duplicate"] is False
    assert again["data"]["logNight"]["duplicate"] is True
    assert SleepNight.objects.count() == before + 1


def test_impossible_night_is_rejected_and_counted_as_rejected_not_failed(client):
    out = gql(client, LOG, "LogNight", b=400, a=500, k="retry-key-2")
    assert out["errors"][0]["extensions"]["code"] == "REJECTED"
    health = gql(client, "{ accessHealth { successPercent operations { name rejected errors } } }")
    assert health["data"]["accessHealth"]["successPercent"] == 100
    assert health["data"]["accessHealth"]["operations"] == [{"name": "LogNight", "rejected": 1, "errors": 0}]


def test_lesson_and_check_in_move_the_program_on_once(client):
    gql(client, 'mutation { completeLesson(patientId: "1", week: 3) { duplicate } }')
    first = gql(client, CHECK, "CheckIn", w=3, k="week-three-key")
    again = gql(client, CHECK, "CheckIn", w=3, k="week-three-key")
    assert first["data"]["submitCheckIn"]["patient"]["week"] == 4
    assert again["data"]["submitCheckIn"] == {"duplicate": True, "patient": {"week": 4}}
    assert CheckIn.objects.filter(patient_id=1, week=3).count() == 1


def test_mood_answer_flags_the_care_team(client):
    gql(client, CHECK, "CheckIn", w=3, k="mood-flag-key")
    rows = gql(client, "{ outcomes { id flags } }")["data"]["outcomes"]
    assert "Mood follow-up" in next(r for r in rows if r["id"] == "1")["flags"]


def test_partner_report_withholds_small_groups(client):
    lines = gql(client, "{ partnerReport { sponsor measured suppressed responderPercent } }")["data"]["partnerReport"]
    small = next(line for line in lines if line["sponsor"] == "Lakeside Pilot Clinic")
    assert small["suppressed"] and small["responderPercent"] is None
    assert any(not line["suppressed"] for line in lines)
    assert "Maya" not in client.get("/partner-report.csv").content.decode()


def test_health_and_deep_queries(client):
    assert client.get("/health").json() == {"status": "ok", "patients": 26}
    assert gql(client, "{ patient(id: \"999\") { name } }")["errors"][0]["message"] == "No such patient."
