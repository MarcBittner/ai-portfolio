import random
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from tunnelplan import service
from tunnelplan.main import app
from tunnelplan.sample import sample_package

client = TestClient(app)


def test_two_visitors_do_not_see_each_others_package():
    mine, yours = client.get("/api/sample").json(), client.get("/api/sample").json()
    mine["settings"]["min_paths"] = 2
    mine["changes"] = mine["changes"][:3]
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(lambda p: client.post("/api/analyze", json=p).json(), [mine, yours] * 3))
    assert [len(r["submitted"]["pastes"]) for r in got] == [3, 14] * 3


@pytest.mark.parametrize("breakit,says", [
    (lambda p: p["devices"][0].update(config="hello world"), "EAST-OUT"),
    (lambda p: p["devices"][0].update(config=""), "EAST-OUT"),
    (lambda p: p["devices"].append(p["devices"][0]), "twice"),
    (lambda p: p["changes"][0].update(device="NOBODY"), "NOBODY"),
    (lambda p: p["changes"][0].update(text="interface Tunnel11\n ip mtu lots\n"), "expected a number"),
    (lambda p: p.update(run={"done": ["C99"], "failed": []}), "C99"),
])
def test_bad_input_is_refused_with_the_gateway_named(breakit, says):
    p = sample_package()
    breakit(p)
    r = client.post("/api/analyze", json=p)
    assert r.status_code == 422 and says in str(r.json()["detail"])


def test_a_damaged_config_never_crashes_the_reader():
    rng = random.Random(7)
    for _ in range(60):
        p = sample_package()
        p["devices"] = [d for d in p["devices"] if d["site"] in ("EAST", "HARROW", "RIDGE")]
        p["changes"] = [c for c in p["changes"] if c["device"] in {d["name"] for d in p["devices"]}]
        item = rng.choice(p["devices"] + p["changes"])
        key = "config" if "config" in item else "text"
        lines = item[key].splitlines()
        for _ in range(4):
            i = rng.randrange(len(lines))
            words = lines[i].split(" ")
            act = rng.choice(["cut", "drop", "swap"])
            if act == "cut":
                lines[i] = " ".join(words[:rng.randrange(len(words) + 1)])
            elif act == "drop":
                lines[i] = " ".join(w for w in words if rng.random() > 0.3)
            else:
                words[rng.randrange(len(words))] = rng.choice(["x", "999.1.1.1", "[", "-1", "/", '"', "0"])
                lines[i] = " ".join(words)
        item[key] = "\n".join(lines)
        assert client.post("/api/analyze", json=p).status_code in (200, 422)


def test_oversized_package_is_refused():
    r = client.post("/api/analyze", content=b"x" * 2_000_001, headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_a_retire_step_cannot_be_marked_done_before_its_add_step():
    p = service.bridge(sample_package())
    p["run"] = {"done": ["C01b"], "failed": []}
    assert client.post("/api/analyze", json=p).status_code == 422
