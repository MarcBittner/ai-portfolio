"""The whole thing with a real MLflow store and registry: refusal, release, alias, endpoint, restart."""

import threading
import time

import pytest
from fastapi.testclient import TestClient

from signoff import answer, configs, index
from signoff.app import create_app
from signoff.manual import pages
from signoff.questions import QUESTIONS
from signoff.registry import BASE, Registry


@pytest.fixture(scope="module")
def state_dir(tmp_path_factory):
    path = tmp_path_factory.mktemp("state")
    Registry(path)
    return path


@pytest.fixture(scope="module")
def app(state_dir):
    return create_app(state_dir)


@pytest.fixture
def visitor(app):
    return TestClient(app)


def build(client, repair):
    assert client.post("/api/build", json={"repair": repair}).status_code == 202
    while (job := client.get("/api/job").json())["running"]:
        time.sleep(0.1)
    assert not job["error"]
    return client.get("/api/state").json()


def ask(client, question="q18"):
    reply = client.post("/api/ask", json={"question_id": question})
    assert reply.status_code == 200
    return reply.json()


def alias(registry, client):
    return int(registry.champion(registry.name_for(client.cookies["visitor"])).version)


def test_every_prompt_the_app_can_make_has_a_recorded_answer():
    saved = answer.recorded()["answers"]
    for config in configs.all_configs():
        chunks = index.build(pages(config["edition"]), config["chunking"], config["size"], config["attach"])
        for q in QUESTIONS:
            found = index.search(chunks, q["question"], config["top_k"])
            assert answer.key(answer.prompt(q["question"], found)) in saved


def test_first_visit_is_held_with_the_dropped_warning(visitor):
    got = visitor.get("/api/state").json()
    assert got["verdict"] == "Held. Version 3 stays in service."
    assert got["headline"]["safety"] and "forming plate" in got["headline"]["question"]
    assert [s["name"] for s in got["headline"]["new"]["steps"] if not s["passed"]] == ["answer"]


def test_a_refusal_leaves_the_alias_and_a_release_moves_it(state_dir, visitor):
    registry = Registry(state_dir)
    visitor.get("/api/state")
    held = build(visitor, "sections")
    assert held["decision"] == "held" and alias(registry, visitor) == 3
    assert ask(visitor)["serving"]["version"] == 3
    released = build(visitor, "restore")
    assert released["decision"] == "released" and alias(registry, visitor) == released["build"]
    reply = ask(visitor)
    assert reply["serving"]["version"] == released["build"]
    assert reply["serving"]["build"] != reply["other"]["build"]
    assert "9 N·m" in reply["serving"]["text"] and "12 N·m" in reply["other"]["text"]

    back = visitor.post("/api/rollback").json()
    assert back["verdict"] == "Rolled back. Version 3 answers again."
    assert alias(registry, visitor) == 3 and ask(visitor)["serving"]["version"] == 3

    name = registry.name_for(visitor.cookies["visitor"])
    run = registry.version(name, released["build"]).run_id
    params = registry.client.get_run(run).data.params
    assert params["edition"] == "ed4r" and params["delta_table_version"] == "2" and params["edition_fingerprint"]
    traces = registry.client.search_traces(locations=[registry.builds], max_results=100,
                                           filter_string=f"metadata.mlflow.sourceRun = '{run}'")
    assert len(traces) == 30
    assert {"search", "answer"} <= {s.name for s in traces[0].data.spans}
    assert {"search", "grounding", "answer"} <= {a.name for a in traces[0].info.assessments}


def test_visitors_do_not_see_each_other_and_reset_restores(app, state_dir):
    one, two = TestClient(app), TestClient(app)
    one.get("/api/state")
    two.get("/api/state")
    first = two.get("/api/state").json()
    assert build(one, "restore")["decision"] == "released"
    assert two.get("/api/state").json() == first
    assert one.post("/api/reset").json() == first


def test_two_presses_at_once_make_one_version(state_dir, visitor):
    visitor.get("/api/state")
    presses = [threading.Thread(target=visitor.post, args=("/api/build",), kwargs={"json": {"repair": "restore"}})
               for _ in range(2)]
    for p in presses:
        p.start()
    for p in presses:
        p.join()
    while visitor.get("/api/job").json()["running"]:
        time.sleep(0.1)
    got = visitor.get("/api/state").json()
    assert [v["version"] for v in got["versions"]] == [1, 2, 3, 4, 5]
    assert sum(v["champion"] for v in got["versions"]) == 1


def test_a_restart_keeps_the_champion(state_dir, visitor):
    visitor.get("/api/state")
    released = build(visitor, "restore")
    again = TestClient(create_app(state_dir))
    again.cookies = visitor.cookies
    assert again.get("/api/state").json()["champion"] == released["champion"] == 5


def test_the_same_input_gives_the_same_scores(app):
    a, b = TestClient(app), TestClient(app)
    for c in (a, b):
        c.get("/api/state")
    assert build(a, "warnings")["scores"] == build(b, "warnings")["scores"]


def test_a_dead_model_counts_as_failed_and_releases_nothing(state_dir, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    registry = Registry(state_dir)
    version = registry.build("f" * 16, "restore")
    name = registry.name_for("f" * 16)
    results = registry.results(registry.version(name, version).run_id)
    assert len(results) == 30 and all(r["failed"] for r in results)
    assert int(registry.champion(name).version) == 3
    serving = registry.ask("f" * 16, "q18", version)[0]
    assert serving["by"] == "rule-based answer, the live model did not reply"
    registry.forget("f" * 16)
    assert registry.name_for("f" * 16) == BASE


def test_only_listed_choices_are_taken_and_controls_say_why(visitor):
    visitor.get("/api/state")
    assert visitor.post("/api/build", json={"repair": "rm -rf"}).status_code == 422
    assert visitor.post("/api/ask", json={"question_id": "x" * 10000}).status_code == 422
    refused = visitor.post("/api/rollback")
    assert refused.status_code == 200
    visitor.post("/api/rollback")
    assert "nothing to roll back" in visitor.post("/api/rollback").json()["detail"]
    assert visitor.get("/health").json() == {"ok": True}
