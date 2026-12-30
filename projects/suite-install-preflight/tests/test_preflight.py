import subprocess

from fastapi.testclient import TestClient

from preflight.api import app
from preflight.samples import SAMPLES

web = TestClient(app)


def check(sample="solar", **changes):
    return web.post("/api/check", json={**SAMPLES[sample]["env"], **changes})


def blocks(body):
    return {f["rule"] for f in body["findings"] if f["level"] == "block"}


def test_the_old_site_is_a_no_go_for_each_planted_reason():
    body = check("water").json()
    assert not body["go"]
    assert blocks(body) == {
        "ocp-version", "capacity", "db-version", "db-charset", "kafka-brokers", "cert-expiry", "rpo",
        "restore-untested", "rehearsal",
    }


def test_the_ready_site_is_a_go():
    body = check().json()
    assert body["go"] and body["findings"] == []


def test_one_worker_fewer_than_needed_blocks():
    needed = check().json()["capacity"]["workers_needed"]
    assert check(workers=needed).json()["go"]
    assert blocks(check(workers=needed - 1).json()) == {"capacity"}


def test_backups_may_equal_the_recovery_point_but_not_exceed_it():
    assert check(backup_hours=4, rpo_hours=4).json()["go"]
    assert blocks(check(backup_hours=5, rpo_hours=4).json()) == {"rpo"}


def test_monitor_needs_kafka():
    assert blocks(check(apps=["monitor"], kafka_brokers=0).json()) == {"kafka-missing"}
    assert check(apps=["manage"], kafka_brokers=0).json()["go"]


def test_bad_input_names_the_field():
    for changes, field in (({"workers": None}, "workers"), ({"apps": []}, "apps"), ({"users": 0}, "users")):
        res = check(**changes)
        assert res.status_code == 422
        assert res.json()["field"] == field


def test_an_upgrade_plan_can_go_back_to_the_old_system():
    plan = check("water").json()["plan"]
    cutover = next(s for s in plan if s["step"] == "Cutover")
    assert "old system" in cutover["rollback"]


def test_the_check_script_is_valid_bash():
    script = check().json()["script"]
    assert subprocess.run(["bash", "-n"], input=script, text=True).returncode == 0


def test_the_page_is_served():
    assert "Suite install preflight" in web.get("/").text
