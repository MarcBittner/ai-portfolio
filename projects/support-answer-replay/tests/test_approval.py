"""An approval holds only for the build and the text it was checked on, and it happens once."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from answer_replay import flows
from answer_replay.api import create_app
from answer_replay.service import Service
from answer_replay.store import Refusal

STOLEN = "someone stole my phone, block it"


def versions(service, answer="A-15"):
    with service.store.read() as c:
        return [(v["version"], v["approved_for"]) for v in service.store.versions(c, answer)]


def test_approval_after_a_newer_build_is_refused_and_can_be_redone(tmp_path):
    app = create_app(tmp_path)
    client = TestClient(app)
    service = app.state.libraries.named(client.get("/api/overview").json()["library"])
    drafted = client.post("/api/answers/A-15/repair").json()
    assert drafted["status"] == "waiting" and drafted["build"] == "8.4.0"
    assert drafted["controls"] == ["Account", "Security", "Suspend service"]
    assert client.post("/api/builds/8.4.1/publish").status_code == 201

    refused = client.post(f"/api/repairs/{drafted['id']}/approve")
    assert refused.status_code == 409
    assert "checked on 8.4.0, the current build is 8.4.1" in refused.json()["detail"]
    assert versions(service) == [(1, "8.3.0")]
    kept = client.get("/api/overview").json()["waiting"]
    assert [(r["id"], r["map_hash"], r["stale"], r["status"], r["message"]) for r in kept] == [
        (drafted["id"], drafted["map_hash"], True, "waiting", drafted["message"])]
    assert client.post(f"/api/repairs/{drafted['id']}/approve").status_code == 409

    again = client.post(f"/api/repairs/{drafted['id']}/redraft").json()
    assert (again["build"], again["controls"], again["stale"]) == ("8.4.1", ["My line", "Suspend service"], False)
    assert client.post(f"/api/repairs/{drafted['id']}/approve").json()["version"] == 2
    assert versions(service) == [(1, "8.3.0"), (2, "8.4.1")]


def test_each_build_gets_the_version_that_works_there(service):
    assert service.ask(STOLEN, "8.4.0").status == "no_verified_answer"
    service.publish("8.4.1")
    service.decide(service.draft("A-15")["id"], "approve")
    assert service.ask(STOLEN, "8.4.1").evidence.version == 2
    assert service.ask(STOLEN, "8.3.0").evidence.version == 1
    assert service.ask(STOLEN, "8.4.0").status == "no_verified_answer"


def test_rejecting_publishes_nothing_and_allows_a_new_draft(service):
    first = service.draft("A-07")
    assert service.draft("A-07")["id"] == first["id"]
    assert service.decide(first["id"], "reject")["status"] == "rejected"
    assert versions(service, "A-07") == [(1, "8.3.0")]
    with pytest.raises(Refusal):
        service.decide(first["id"], "approve")
    assert service.draft("A-07")["id"] != first["id"]


def test_an_answer_with_no_route_never_waits_for_approval(service):
    r = service.draft("A-21")
    assert (r["status"], r["message"]) == ("no_route", "No route in this map.")
    assert service.waiting() == []


def test_the_same_steps_are_never_proposed_as_a_repair(service):
    r = service.draft("A-03")
    assert r["status"] == "no_route" and "already right for some customers" in r["message"]


def test_a_waiting_repair_survives_a_new_process(service, tmp_path):
    rid = service.draft("A-12")["id"]
    service.close()
    script = ("import sys; from pathlib import Path; from answer_replay.service import Service\n"
              "s = Service(Path(sys.argv[1])); print(s.waiting()[0]['id'], s.decide(sys.argv[2], 'approve')['status'])")
    done = subprocess.run([sys.executable, "-c", script, str(tmp_path), rid], check=False, capture_output=True,
                          text=True, env={"PYTHONPATH": ":".join(sys.path)}, timeout=60)
    assert done.stdout.split() == [rid, "approved"], done.stderr


def test_the_reply_is_about_this_approval_even_if_a_late_one_writes_last(service, monkeypatch):
    rid = service.draft("A-24")["id"]
    advance = flows.advance

    def then_a_late_one(graph, thread, value):
        after = advance(graph, thread, value)
        graph.update_state(flows.place(thread), {"status": "closed", "message": "This repair was already decided."})
        return after
    monkeypatch.setattr(flows, "advance", then_a_late_one)
    r = service.decide(rid, "approve")
    assert (r["status"], r["version"], r["message"]) == ("approved", 2, "Published as version 2.")


@pytest.mark.parametrize("processes", [1, 2])
def test_two_approvals_at_once_publish_one_version(service, tmp_path, processes):
    """Two services on one folder stand for two processes: they share files and no locks."""
    rid = service.draft("A-24")["id"]
    services = [service, service if processes == 1 else Service(tmp_path)]

    def approve(s):
        try:
            return s.decide(rid, "approve")["status"]
        except Refusal:
            return "refused"
    with ThreadPoolExecutor(2) as pool:
        results = sorted(pool.map(approve, services))
    assert versions(service, "A-24") == [(1, "8.3.0"), (2, "8.4.0")]
    assert "approved" in results
    if processes == 1:
        assert results == ["approved", "refused"]
    else:
        services[1].close()


def test_reset_brings_back_the_first_state(service):
    rid = service.draft("A-15")["id"]
    service.publish("8.4.1")
    service.reset()
    o = service.overview()
    assert (o["current"], o["next"], o["waiting"], o["gaps"], o["answers"]) == ("8.4.0", "8.4.1", [], [], 24)
    with pytest.raises(LookupError):
        service.decide(rid, "approve")
