from platform_core import migration
from platform_core.models import Application, Conflict, LegacyCase, Outbox, Quarantine


def test_backfill_resumes_from_its_watermark_and_quarantines(seeded):
    first = migration.backfill()
    assert first["inserted"] == 44 and first["quarantined"] == 1
    migration.backfill()
    assert migration.backfill()["remaining_per_node"] == {"central": 0, "east": 0, "west": 0}
    assert Application.objects.count() == LegacyCase.objects.count() - Quarantine.objects.count() == 119


def test_catch_up_applies_each_legacy_write_once(migrated):
    migration.old_system_activity()
    assert migration.verify()["ready_to_cut_over"] is False
    assert migration.catch_up()["updated"] == 6
    replay = migration.catch_up(replay=True)
    assert replay["unchanged"] == 6 and replay["updated"] == 0


def test_two_sided_edit_is_held_not_overwritten(migrated):
    raced = migration.race()
    assert migration.deliver()["held_as_conflict"] == [raced["reference"]]
    node, case_no = raced["reference"].split("-")
    row = LegacyCase.objects.get(node=node.lower(), case_no=int(case_no))
    assert migration.STATUS[row.status_code] == raced["old_system"]
    migration.catch_up()
    assert Application.objects.get(reference=raced["reference"]).status == raced["platform"]
    migration.resolve_conflicts("legacy")
    assert not Conflict.objects.exists()
    assert Application.objects.get(reference=raced["reference"]).status == raced["old_system"]


def test_cutover_opens_only_when_both_sides_agree(migrated):
    migration.adjudicate_batch()
    assert "decisions not yet written back" in migration.verify()["blockers"]
    assert len(migration.deliver()["written_back"]) == 10
    migration.repair_quarantined()
    migration.catch_up()
    result = migration.verify()
    assert result["blockers"] == [] and result["ready_to_cut_over"]
    assert not Outbox.objects.filter(delivered=False).exists()


def test_platform_wins_resolution_writes_the_old_system(migrated):
    raced = migration.race()
    migration.deliver()
    migration.resolve_conflicts("platform")
    migration.catch_up()
    migration.repair_quarantined()
    migration.catch_up()
    assert migration.verify()["blockers"] == []
    assert Application.objects.get(reference=raced["reference"]).status == raced["platform"]


def test_queue_query_uses_the_partial_index(seeded):
    plan = migration.query_plan()
    assert "queue_history_pending" in "\n".join(plan["with_partial_index"])
    assert "queue_history_pending" not in "\n".join(plan["without_index"])
    assert "queue_history_pending" in "\n".join(migration.query_plan()["with_partial_index"])
