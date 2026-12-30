from datetime import datetime

from fastapi.testclient import TestClient

from releasecheck.api import app
from releasecheck.checks import check_migration, check_tasks, release_time
from releasecheck.watch import call

client = TestClient(app)

RISKY = """from django.db import migrations, models

class Migration(migrations.Migration):
    operations = [
        migrations.RemoveField(model_name="booking", name="notes"),
        migrations.AddField(model_name="booking", name="channel", field=models.CharField(max_length=20, default="web")),
        migrations.AddIndex(model_name="booking", index=models.Index(fields=["arrive"], name="arrive_idx")),
    ]
"""
SAFE = """from django.db import migrations, models

class Migration(migrations.Migration):
    operations = [
        migrations.AddField(model_name="booking", name="channel", field=models.CharField(max_length=20, null=True)),
    ]
"""
BEFORE = "@shared_task\ndef send_confirmation(booking_id, language='en'):\n    pass\n"


def test_risky_migration_names_each_fault_with_its_line():
    found = check_migration(RISKY)
    assert [(f["rule"], f["line"]) for f in found] == [("remove-field", 5), ("add-required-column", 6), ("locking-index", 7)]


def test_safe_migration_is_clean():
    assert check_migration(SAFE) == []


def test_concurrent_index_needs_a_non_atomic_migration():
    text = "class Migration:\n    operations = [AddIndexConcurrently(model_name='b', index=i)]\n"
    assert [f["rule"] for f in check_migration(text)] == ["concurrent-in-transaction"]
    assert check_migration(text.replace("    operations", "    atomic = False\n    operations")) == []


def test_queued_task_that_the_new_code_cannot_run():
    after = "@shared_task\ndef send_confirmation(booking_id, channel, language='en'):\n    pass\n"
    assert [f["rule"] for f in check_tasks(BEFORE, after)] == ["task-signature"]
    assert check_tasks(BEFORE, "@shared_task\ndef send_confirmation(booking_id, language='en', channel='email'):\n    pass\n") == []
    assert [f["rule"] for f in check_tasks(BEFORE, "@shared_task\ndef send_booking(booking_id):\n    pass\n")] == ["task-gone"]


def test_release_time_moves_off_the_bank_holiday_weekend():
    busy = release_time(datetime(2027, 5, 28, 17, 0))
    assert not busy["ok"] and busy["suggested"] == "2027-06-01T07:00"
    assert release_time(datetime(2027, 3, 9, 10, 0))["ok"]


def test_release_endpoint_gives_one_verdict():
    body = {"migration": RISKY, "tasks_before": "", "tasks_after": "", "when": "2027-05-28T17:00"}
    assert client.post("/api/check", json=body).json()["verdict"] == "split"
    assert client.post("/api/check", json={**body, "migration": SAFE}).json()["verdict"] == "move"
    assert client.post("/api/check", json={**body, "migration": SAFE, "when": "2027-03-09T10:00"}).json()["verdict"] == "go"


def test_bad_input_names_the_field():
    body = {"migration": "def (", "tasks_before": "", "tasks_after": "", "when": "2027-03-09T10:00"}
    r = client.post("/api/check", json=body)
    assert r.status_code == 422 and r.json()["field"] == "migration" and "line 1" in r.json()["error"]
    r = client.post("/api/check", json={**body, "migration": ""})
    assert r.status_code == 422 and r.json()["field"] == "migration"


def test_watch_calls_roll_back_on_a_real_drop_only():
    normal = [40, 42, 45, 41, 43, 44]
    assert call(normal, [39, 43, 44, 40, 45, 42])["decision"] == "keep"
    assert call(normal, [38, 30, 27, 25, 24, 22])["decision"] == "roll_back"
    assert call(normal, [20])["decision"] == "too_soon"
    r = client.post("/api/watch", json={"expected": normal, "actual": [1, -2]})
    assert r.status_code == 422 and r.json()["field"] == "actual"
