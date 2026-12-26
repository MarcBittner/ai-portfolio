import time

import make_sample
import pytest
from fastapi.testclient import TestClient

from enginegate import data, main
from enginegate.jobs import MAX_WAITING, Desk

HEAD = "content,weight,before,after\n"


@pytest.fixture(scope="module")
def client():
    return TestClient(main.app)


def finish(client, **order):
    answer = client.post("/api/jobs", json=order)
    assert answer.status_code == 202, answer.text
    for _ in range(600):
        job = client.get(f"/api/jobs/{answer.json()['id']}").json()
        if job["status"] in ("done", "failed"):
            return job
        time.sleep(0.05)
    raise AssertionError("job did not end")


def test_sample_is_what_the_script_writes():
    assert make_sample.build() == main.SAMPLE.read_text()


def test_queue_gives_the_opening_result(client):
    opening = client.get("/api/setup").json()["test"]
    done = finish(client, action="run", build="production", workers=2)["result"]
    assert done["digest"] == opening["digest"]
    assert done["cells"] == opening["cells"]


def test_own_file_and_its_notes(client):
    rows = "".join(f"{c},1,{b},{b + (5 if c == 'x' else 0) + b % 3},{'big' if b < 45 else 'odd'}\n"
                   for b in range(48) for c in ("control", "x"))
    job = finish(client, action="open", csv="content,weight,before,after,area\n" + rows)
    assert job["result"]["groups"] == ["Everyone", "big"]
    assert job["result"]["notes"] == ["Group 'odd' is left out: a video with 3 people."]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "empty"),
        ("a,b\n1,2\n", "Missing column: content"),
        (HEAD + "x,1,2,3\n", "control"),
        (HEAD + "control,0,2,3\n", "Line 2: weight"),
        (HEAD + "control,1,nan,3\n", "Line 2: before"),
        (HEAD + "control,1,2\n", "Line 2: 3 cells"),
        (HEAD + f'"{"x" * 140_000}",1,2,3\n', "cannot be read as CSV"),
        (HEAD.replace(",", ";") + "control;1;2;3\n", "commas"),
        (HEAD + "control,1,2,3\nx,1,2,3\n", "Each needs 15"),
        (HEAD + "control,1,2,3\nx,1,2,3\n" * 1 + "control,1,2,3\nx,1,2,3\n" * 20, "same 'before'"),
        (HEAD + "".join(f"{c},1,{b},50\n" for b in range(20) for c in ("control", "x")), "no error to measure"),
    ],
)
def test_broken_files_get_a_reason(client, text, message):
    job = finish(client, action="open", csv=text)
    assert job["status"] == "failed"
    assert message in job["error"]


def test_old_mac_line_ends_are_read():
    rows = "".join(f"{c},1,{b},{b % 7}\n" for b in range(20) for c in ("control", "x"))
    assert len(data.read((HEAD + rows).replace("\n", "\r")).video) == 40


def test_answers_are_not_cached(client):
    assert client.get("/api/setup").headers["cache-control"] == "no-store"


def test_bad_orders(client):
    assert client.post("/api/jobs", json={"action": "run", "build": "nope"}).status_code == 422
    assert client.post("/api/jobs", json={"action": "run", "workers": 9}).status_code == 422
    assert client.get("/api/jobs/unknown").status_code == 404
    assert client.post("/api/jobs", content=b"x" * (main.MAX_BODY + 1)).status_code == 413


def test_a_full_desk_refuses():
    desk, gate = Desk(), []
    desk.add(lambda job: [time.sleep(0.01) for _ in iter(lambda: not gate, False)] and {})
    time.sleep(0.05)
    for _ in range(MAX_WAITING):
        desk.add(lambda job: {})
    with pytest.raises(main.Full):
        desk.add(lambda job: {})
    gate.append(1)


def test_limits_on_names():
    rows = "".join(f"v{i},1,{b},{b}\n" for i in range(11) for b in range(20)) + "control,1,2,3\n"
    with pytest.raises(data.BadFile, match="11 videos"):
        data.read(HEAD + rows)
