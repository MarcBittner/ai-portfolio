import asyncio

import pytest
from fastapi.testclient import TestClient

from surgecheck import main, rehearsal

client = TestClient(main.app, raise_server_exceptions=False)


@pytest.fixture
def body():
    s = client.get("/api/sample").json()
    return {"files": s["files"], "original": s["files"], **s["request"]}


def post(path, body, **more):
    r = client.post(path, json={**body, **more})
    return r.status_code, r.json()


def test_guided_path(body):
    _, v = post("/api/check", body)
    assert (v["verdict"], v["total"], v["first_refused_pod"], v["recommended"]) == ("hold", 459, 12, "pool")
    assert "-  maxReplicas: 4\n+  maxReplicas: 12" in v["diff"]
    _, v = post("/api/apply", body, option="pool")
    assert v["verdict"] == "hold" and v["site_fix"] is True
    body["files"] = v["files"]
    _, v = post("/api/apply", body, option="site_settings")
    assert v["verdict"] == "go" and v["recommended"] is None
    assert "+$CFG->lock_factory = '\\core\\lock\\db_record_lock_factory';" in v["diff"]


def test_the_cap_changes_the_request(body):
    _, v = post("/api/apply", body, option="cap", learners=5000)
    assert v["site"]["pods_max"] == 8 and v["verdict"] == "go"


@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"learners": 0}, "Learners online"),
        ({"learners": None}, "Learners online"),
        ({"page_ms": 100, "database_ms": 200}, "cannot be longer"),
        ({"site": "nobody"}, "no site called"),
        ({"max_replicas": 10**9}, "maxReplicas"),
    ],
)
def test_wrong_input_is_a_sentence(body, change, says):
    status, v = post("/api/check", body, **change)
    assert status == 422 and says in v["detail"]


def test_a_huge_file_is_refused(body):
    status, v = post("/api/check", body, files={**body["files"], "sites": "x" * 300_000})
    assert status == 422 and "longer than 200 kB" in v["detail"]


def test_odd_yaml_never_gives_a_server_error(body):
    for text in ("- 1", "kind: Deployment", "kind: Deployment\nmetadata: 5\nspec: []", "&a [*a]", "kind: HorizontalPodAutoscaler\nspec: x", "a: 2020-13-45", "\x00"):
        assert post("/api/check", body, files={**body["files"], "sites": text})[0] == 422
        assert client.post("/api/sites", json={**body["files"], "sites": text}).status_code == 422


def test_rehearsals_take_turns_and_say_when_the_queue_is_full(body, monkeypatch):
    running, most = 0, 0

    async def slow(*_):
        nonlocal running, most
        running += 1
        most = max(most, running)
        await asyncio.sleep(0.4)
        running -= 1
        return {"ok": True}

    monkeypatch.setattr(main.rehearsal, "run", slow)
    monkeypatch.setattr(main, "turn", asyncio.Lock())
    one = main.CheckIn(**body)

    async def crowd():
        return await asyncio.gather(*(main.run_rehearsal(one) for _ in range(7)), return_exceptions=True)

    got = asyncio.run(crowd())
    assert most == 1
    assert [getattr(g, "status_code", 200) for g in got].count(409) == 7 - main.MOST_WAITING
    assert main.waiting == 0


def test_a_database_that_does_not_start_is_424(body, monkeypatch):
    async def broken(*_):
        raise rehearsal.psycopg.OperationalError("no")

    monkeypatch.setattr(main.rehearsal, "run", broken)
    status, v = post("/api/rehearse", body)
    assert status == 424 and "still holds" in v["detail"]


def test_health_and_unknown_page():
    assert client.get("/health").status_code == 200
    assert client.get("/secret").status_code == 404
