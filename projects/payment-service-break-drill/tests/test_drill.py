"""The hard part, against real MariaDB, Nginx and Ansible. Skipped where they are not installed."""

import shutil
import uuid

import pytest

from breakdrill.cluster import find_binary
from breakdrill.drill import Service

needs_servers = pytest.mark.skipif(
    not (find_binary("mariadbd") and find_binary("nginx") and shutil.which("ansible-playbook")),
    reason="needs mariadbd, nginx and ansible-playbook",
)
pytestmark = needs_servers


@pytest.fixture(scope="module")
def service(tmp_path_factory):
    s = Service(tmp_path_factory.mktemp("drill"))
    s.start()
    yield s
    s.stop()


def step(run, step_id):
    return next(s for s in run["steps"] if s["id"] == step_id)


def test_a_payment_sent_twice_arrives_once(service):
    key = str(uuid.uuid4())
    assert service.client.pay(key)[0] == 201
    assert service.client.pay(key)[0] == 200
    assert service.cluster.keys().count(key) == 1


def test_primary_taken_away_loses_nothing_and_the_old_primary_is_refused_writes(service):
    run = service.run("primary", weakness=False)
    r = run["result"]
    assert r["recovered"] and r["accepted"] > 0
    assert (r["lost"], r["doubled"]) == (0, 0), run
    assert r["resent"] > 0 and r["verdict"]["kept"]
    assert "read-only" in step(run, "refuse")["log"].lower()
    assert step(run, "refuse")["status"] == "ok"


def test_failover_playbook_can_be_run_again_without_harm(service):
    service.run("primary", weakness=False, restore_after=False)
    assert service.playbook("failover")["changed"] == 0
    assert service.client.pay(str(uuid.uuid4()))[0] == 201
    service.rebuild()


def test_a_replica_that_is_behind_loses_accepted_payments(service):
    r = service.run("primary", weakness=True)["result"]
    assert r["lost"] > 0 and r["doubled"] == 0
    assert r["verdict"]["broken"] == ["lost"] and r["verdict"]["step"] == "How far behind is the replica?"


def test_deleted_table_is_restored_to_the_moment_before(service):
    run = service.run("table", weakness=False, when=3)
    r = run["result"]
    assert r["recovered"] and (r["lost"], r["doubled"]) == (0, 0), run
    assert "DROP TABLE" in step(run, "audit")["log"]
    assert step(run, "audit")["pci"]["id"] == "10.2.1"


def test_without_the_binary_log_payments_after_the_backup_are_gone(service):
    r = service.run("table", weakness="no_log", when=3)["result"]
    assert r["recovered"] and r["lost"] > 0
    assert r["verdict"]["step"] == "Replay the binary log"


def test_a_backup_nobody_restored_does_not_load(service):
    run = service.run("table", weakness="untested", when=3)
    r = run["result"]
    assert not r["recovered"] and r["lost"] == r["accepted"]
    assert r["verdict"]["step"] == "Load the backup"
    assert "ERROR" in step(run, "load")["log"]
    assert service.client.pay(str(uuid.uuid4()))[0] == 201, "the service is put back after a failed run"


def test_one_application_server_stopped(service):
    r = service.run("app", weakness=False)["result"]
    assert r["recovered"] and (r["lost"], r["doubled"]) == (0, 0)
    assert r["down"] < 5


def test_an_expired_certificate_is_replaced(service):
    run = service.run("cert", weakness=False)
    r = run["result"]
    assert r["recovered"] and r["down"] > 0 and r["lost"] == 0
    assert step(run, "renew")["pci"]["id"] == "4.2.1"
