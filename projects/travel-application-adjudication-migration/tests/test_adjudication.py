from datetime import date

import pytest

from travel_adjudication import service
from travel_adjudication.models import Application, LegacyRecord


def make(**kw):
    base = {
        "legacy_id": "T1", "given_name": "A", "family_name": "B", "birth_date": date(1980, 1, 1),
        "country": "BR", "category": "B1", "status": "pending", "filed_on": date(2026, 11, 1),
        "passport_expiry": date(2030, 1, 1), "stay_days": 30, "prior_denials": 0, "has_sponsor": True,
        "legacy_status": "P", "source_checksum": "x",
    }
    return Application.objects.create(**{**base, **kw})


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("overrides", "outcome", "codes"),
    [
        ({}, "approved", []),
        ({"passport_expiry": date(2027, 3, 1)}, "denied", ["PASSPORT_VALIDITY"]),
        ({"category": "F1", "has_sponsor": False}, "denied", ["NO_SPONSOR"]),
        ({"category": "B2", "stay_days": 200}, "referred", ["STAY_EXCEEDS_LIMIT"]),
        ({"category": "B1", "stay_days": 200}, "approved", []),
        ({"prior_denials": 2}, "referred", ["PRIOR_DENIALS"]),
        ({"prior_denials": 3, "passport_expiry": date(2027, 1, 1)}, "denied", ["PASSPORT_VALIDITY", "PRIOR_DENIALS"]),
    ],
)
def test_rules(overrides, outcome, codes):
    got, reasons = service.evaluate(make(**overrides))
    assert got == outcome
    assert [r["code"] for r in reasons] == codes


@pytest.mark.django_db
def test_same_inputs_record_one_decision():
    a = make()
    assert service.adjudicate(a)[1] is True
    assert service.adjudicate(a)[1] is False
    assert a.decisions.count() == 1


def test_decision_goes_stale_when_the_source_row_changes(synced):
    pk = Application.objects.get(legacy_id="L0001").id
    assert synced.post(f"/api/v2/applications/{pk}/adjudicate").json()["application"]["decision"]["stale"] is False
    LegacyRecord.objects.filter(legacy_id="L0001").update(stay_days=11)
    synced.post("/api/ops/sync")
    assert synced.get(f"/api/v2/applications/{pk}").json()["decision"]["stale"] is True
    redone = synced.post(f"/api/v2/applications/{pk}/adjudicate").json()
    assert redone["created"] is True
    assert redone["application"]["decision"]["stale"] is False


def test_parity_counts_agreement_with_the_old_system(synced):
    synced.post("/api/ops/adjudicate-all")
    parity = synced.get("/api/ops/reconcile").json()["parity"]
    assert parity["compared"] > 0
    assert parity["agree"] + len(parity["disagree"]) == parity["compared"]


def test_adjudicate_unknown_application_is_a_structured_404(synced):
    resp = synced.post("/api/v2/applications/9999/adjudicate")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"
