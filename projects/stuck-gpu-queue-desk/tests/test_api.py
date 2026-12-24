import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from stuckqueue import intake, main
from stuckqueue.samples import SAMPLES, build

client = TestClient(main.app)
FIXTURE = (Path(__file__).parent / "fixtures" / "management_get.json").read_text()
T = 1766545920


def line(**kw):
    base = {"ts": T, "event": "done", "key": "a", "attempt": 1, "model": "image-fast", "reply": "sync"}
    return json.dumps({**base, "gpu": "gpu-01", "gpu_s": 2.0, "deadline": T + 5, **kw})


def own(dump=FIXTURE, log=None, **extra):
    return {"dump": dump, "log": log if log is not None else line(), **extra}


def test_a_dump_from_a_real_management_api():
    r = client.post("/api/queue", json=own()).json()
    jobs = {g["id"]: g["jobs"] for g in r["groups"]}
    # a:1 and b:1 are past their deadline, a:2 is live, v:2 repeats v:1, n has a webhook and a timestamp,
    # and the last message has no headers at all.
    assert jobs == {"dead": 2, "sync": 1, "copy": 1, "webhook": 2, "unknown": 1}


def test_the_sample_files_give_the_same_answer_when_a_visitor_sends_them():
    dump, log = build(SAMPLES["host-back"])
    ours = client.post("/api/queue", json={"incident": "host-back"}).json()
    theirs = client.post("/api/queue", json={"dump": dump, "log": log}).json()
    for k in ("headline", "explain", "groups", "minutes", "timeline"):
        assert ours[k] == theirs[k]


@pytest.mark.parametrize(
    ("body", "words"),
    [
        ({"incident": "nope"}, "Choose one"),
        ({}, "Choose one"),
        ({"dump": FIXTURE}, "Both files"),
        (own(dump="[{"), "does not parse"),
        (own(dump="hello"), "Line 1 of the queue dump"),
        (own(dump='[{"a": 1}]'), "no properties"),
        (own(dump="[" * 100_000), "does not parse"),
        (own(log="{}"), "Line 1 of the job log needs a ts"),
        (own(log="[]"), "job log is empty"),
        (own(log=line() + "\n" + line(gpu_s="fast")), "Line 2 of the job log"),
        (own(log=line(event="accepted")), "no done event"),
        (own(log=line() + "\n" + line(ts=T - 90_000)), "six hours"),
        ({"incident": "host-back", "settings": {"gpus": -1}}, "settings gpus"),
        ({"incident": "host-back", "settings": {"attempts": "many"}}, "settings attempts"),
        ({"incident": "video-batch", "settings": {"sync_rate": 5}}, "no callers on the line"),
        ({"incident": "host-back", "settings": {"typo": 1}}, "typo"),
    ],
)
def test_bad_input_says_what_is_wrong(body, words):
    r = client.post("/api/queue", json=body)
    assert r.status_code == 422
    assert words in r.json()["error"]


def test_an_empty_queue_is_not_an_incident():
    r = client.post("/api/queue", json=own(dump="[]")).json()
    assert (r["kind"], r["headline"]) == ("empty", "The queue is empty.")
    assert client.post("/api/options", json=own(dump="[]")).status_code == 200


def test_too_large_is_refused():
    r = client.post("/api/queue", content=b"x" * (main.MAX_BODY + 1))
    assert r.status_code == 413 and "14 MB" in r.json()["error"]
    many = json.dumps([{"properties": []}] * (intake.MAX_MESSAGES + 1))
    assert "20,001" in client.post("/api/queue", json=own(dump=many)).json()["error"]


def test_kill_run_and_undo_lose_nothing():
    steps = [{"do": "kill", "after": 4000}, {"do": "run"}, {"do": "undo"}]
    r = client.post("/api/rehearse", json={"incident": "host-back", "steps": steps}).json()
    killed, ran, undone = r["ledger"]
    assert killed["killed"] and killed["both_places"] == 1
    assert ran["queue"] == r["live"] and ran["parked"] == r["dead"] + 1 and ran["parked_twice"] == 1
    assert undone["queue"] == r["before"] and undone["parked"] == 0
    for step in r["ledger"]:
        assert (step["lost"], step["live_doubled"], step["live_kept"]) == (0, 0, r["live"])


def test_the_rehearsal_says_how_many_parked_callers_are_still_on_the_line():
    view = client.post("/api/queue", json={"incident": "host-back"}).json()
    r = client.post("/api/rehearse", json={"incident": "host-back"}).json()
    jobs = {g["id"]: g["jobs"] for g in view["groups"]}
    assert r["dead"] - r["before_next_pass"] == jobs["dead"] + jobs["copy"]
    assert r["live"] + r["before_next_pass"] == jobs["sync"] + jobs["webhook"]


def test_the_numbers_the_readme_promises():
    steps = [{"do": "kill", "after": 4541}, {"do": "run"}]
    r = client.post("/api/rehearse", json={"incident": "host-back", "steps": steps}).json()
    last = r["ledger"][-1]
    assert (r["before"], last["queue"], last["lost"], last["live_doubled"]) == (9425, 344, 0, 0)
    rows = {x["id"]: x for x in client.post("/api/options", json={"incident": "host-back"}).json()["rows"]}
    assert [rows[i]["recovered_min"] for i in ("wait", "add", "purge", "keep")] == [None, None, None, 2]


def test_two_visitors_do_not_change_each_other():
    bodies = [{"incident": i, "settings": s} for i in SAMPLES for s in ({}, {"gpus": 40})]
    alone = [client.post("/api/queue", json=b).json() for b in bodies]
    with ThreadPoolExecutor(6) as pool:
        together = list(pool.map(lambda b: client.post("/api/queue", json=b).json(), bodies))
    assert together == alone


def test_own_mix_matches_the_same_way_out():
    rows = client.post("/api/options", json={"incident": "host-back"}).json()["rows"]
    keep = next(r for r in rows if r["id"] == "keep")
    mix = client.post("/api/plan", json={"incident": "host-back", "levers": {"park": "every"}}).json()
    assert all(mix[k] == keep[k] for k in mix)


def test_the_download_is_the_code_that_was_rehearsed():
    assert client.get("/api/drain.py").text == Path(main.drain.__file__).read_text()
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/incidents/nope/queue.json").status_code == 404
