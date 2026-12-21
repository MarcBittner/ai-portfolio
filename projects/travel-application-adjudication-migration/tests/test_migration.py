import pytest

from travel_adjudication import service
from travel_adjudication.models import Application, LegacyRecord, Quarantine


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("DOE, JANE", ("Jane", "Doe")), ("Jane van Doe", ("Jane Van", "Doe")), ("  Ana  Ruiz", ("Ana", "Ruiz"))],
)
def test_names_in_both_legacy_styles(raw, expected):
    assert service.parse_name(raw) == expected


def test_unreadable_name_is_rejected():
    with pytest.raises(ValueError):
        service.parse_name("Cher")


@pytest.mark.parametrize("raw", ["03/14/1985", "1985-03-14", "19850314"])
def test_three_legacy_date_formats_read_the_same_day(raw):
    assert service.parse_date(raw).isoformat() == "1985-03-14"


def test_sync_quarantines_unreadable_rows_and_migrates_the_rest(synced):
    assert Application.objects.count() == 34
    assert sorted(Quarantine.objects.values_list("legacy_id", flat=True)) == ["L0006", "L0012"]


def test_sync_twice_changes_nothing(synced):
    before = list(Application.objects.order_by("id").values_list("id", "source_checksum"))
    again = synced.post("/api/ops/sync").json()
    assert again == {"inserted": 0, "updated": 0, "unchanged": 34, "quarantined": 2}
    assert list(Application.objects.order_by("id").values_list("id", "source_checksum")) == before


def test_reconcile_sees_legacy_drift_and_sync_closes_it(synced):
    assert synced.get("/api/ops/reconcile").json()["in_sync"] is True
    synced.post("/api/ops/legacy-writes")
    drift = synced.get("/api/ops/reconcile").json()
    assert drift["changed_since_sync"] == ["L0002", "L0004", "L0008", "L0010"]
    assert drift["not_yet_migrated"] == ["L0037", "L0038"]
    assert drift["orphaned_in_new"] == ["L0036"]
    assert drift["in_sync"] is False
    counts = synced.post("/api/ops/sync").json()
    assert (counts["inserted"], counts["updated"]) == (2, 4)
    closed = synced.get("/api/ops/reconcile").json()
    assert closed["in_sync"] is True
    assert closed["orphaned_in_new"] == ["L0036"]
    assert Application.objects.filter(legacy_id="L0036").exists()


def test_legacy_writes_apply_once(client):
    assert client.post("/api/ops/legacy-writes").json()["applied"] is True
    assert client.post("/api/ops/legacy-writes").json()["applied"] is False
    assert LegacyRecord.objects.filter(legacy_id__in=["L0037", "L0038"]).count() == 2


def test_a_quarantined_row_is_released_when_the_legacy_row_is_fixed(synced):
    LegacyRecord.objects.filter(legacy_id="L0006").update(dob_raw="1990-01-02")
    counts = synced.post("/api/ops/sync").json()
    assert counts["inserted"] == 1
    assert not Quarantine.objects.filter(legacy_id="L0006").exists()


def test_reset_restores_the_seed(synced):
    synced.post("/api/ops/legacy-writes")
    assert synced.post("/api/ops/reset").json() == {"reset": True}
    assert LegacyRecord.objects.count() == 36
    assert Application.objects.count() == 0
