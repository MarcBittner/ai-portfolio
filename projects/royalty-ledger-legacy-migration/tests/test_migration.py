from royalty_ledger import service
from royalty_ledger.models import LegacyUsage, Quarantine, Usage


def test_sync_quarantines_the_two_unreadable_rows(client):
    out = client.post("/api/ops/sync").json()
    assert (out["inserted"], out["quarantined"]) == (58, 2)
    assert sorted(q["legacy_id"] for q in out["quarantine"]) == ["U0007", "U0015"]


def test_sync_twice_changes_nothing(synced):
    before = list(Usage.objects.order_by("id").values_list("id", "source_checksum"))
    again = synced.post("/api/ops/sync").json()
    assert (again["inserted"], again["updated"], again["unchanged"]) == (0, 0, 58)
    assert list(Usage.objects.order_by("id").values_list("id", "source_checksum")) == before


def test_formats_normalise_to_one_shape(synced):
    assert set(Usage.objects.values_list("period", flat=True).distinct()) == {
        service.parse_period("2026-07"), service.parse_period("08/2026"), service.parse_period("Sep 2026")}
    assert all(len(i) == 12 and i == i.upper() for i in Usage.objects.values_list("isrc", flat=True))
    assert service.parse_plays("1,204") == 1204


def test_reconcile_sees_drift_and_sync_closes_it(synced):
    assert synced.get("/api/ops/reconcile").json()["in_sync"] is True
    synced.post("/api/ops/legacy-writes")
    drift = synced.get("/api/ops/reconcile").json()
    assert drift["changed_since_sync"] == ["U0002", "U0004", "U0008", "U0010"]
    assert drift["not_yet_migrated"] == ["U0061", "U0062"]
    assert drift["orphaned_in_new"] == ["U0060"]
    counts = synced.post("/api/ops/sync").json()
    assert (counts["inserted"], counts["updated"]) == (2, 4)
    closed = synced.get("/api/ops/reconcile").json()
    assert closed["in_sync"] is True and closed["orphaned_in_new"] == ["U0060"]
    assert Usage.objects.filter(legacy_id="U0060").exists()


def test_legacy_writes_apply_once(client):
    assert client.post("/api/ops/legacy-writes").json()["applied"] is True
    assert client.post("/api/ops/legacy-writes").json()["applied"] is False
    assert LegacyUsage.objects.count() == 61


def test_a_quarantined_row_is_released_when_fixed(synced):
    LegacyUsage.objects.filter(legacy_id="U0015").update(plays_raw="300")
    assert synced.post("/api/ops/sync").json()["inserted"] == 1
    assert not Quarantine.objects.filter(legacy_id="U0015").exists()


def test_reset_restores_the_seed(synced):
    synced.post("/api/ops/legacy-writes")
    assert synced.post("/api/ops/reset").json() == {"reset": True}
    assert LegacyUsage.objects.count() == 60 and Usage.objects.count() == 0
