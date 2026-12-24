import time

import pytest
from fastapi.testclient import TestClient

from guiderun.main import app

client = TestClient(app)


@pytest.fixture
def body():
    s = client.get("/api/samples").json()
    return {"guide": s["samples"][0]["guide"], "original": s["samples"][0]["guide"], "reader": s["reader"], "author": s["author"]}


def test_health():
    assert client.get("/health").status_code == 200


def test_the_guided_path_over_http(body):
    stops = []
    while True:
        r = client.post("/api/run", json=body)
        assert r.status_code == 200, r.text
        r = r.json()
        if not r["finding"]:
            break
        stops.append(r["finding"]["step"])
        body["guide"] = r["fixes"][0]["guide"]
    assert stops == [1, 1, 3, 6, None]
    assert any(x.startswith("+ip link set") for x in r["diff"])


def test_an_unchanged_guide_has_no_diff(body):
    assert client.post("/api/run", json=body).json()["diff"] == []


def test_wrong_input_gets_one_plain_sentence(body):
    same = {**body["reader"], "uplink": "ens4"}
    odd = {**body["reader"], "uplink": "a b; rm"}
    for bad in ({}, {**body, "guide": "x" * 60_001}, {**body, "reader": same}, {**body, "reader": odd}, {**body, "guide": 5}):
        r = client.post("/api/run", json=bad)
        assert r.status_code == 422 and r.json()["error"].endswith("."), r.text
    assert client.post("/api/run", content=b"x" * 200_001).status_code == 413


def test_the_longest_guide_still_answers_in_seconds(body):
    chain = "nft add chain inet filter input '{ type filter hook input priority 0 ; policy drop ; }'\n"
    text = "# T\n" + "".join(f"\n## {n}. S\n```bash\nnft add table inet filter\n{chain if n == 3 else ''}"
                             + "ip route show\n" * 3 + "```\n" for n in range(1, 60))
    start = time.monotonic()
    r = client.post("/api/run", json={**body, "guide": text, "original": ""})
    assert r.json()["finding"]["kind"] == "lockout"
    assert time.monotonic() - start < 8


def test_a_wrong_address_shows_a_way_back():
    r = client.get("/nothing-here", headers={"accept": "text/html"})
    assert r.status_code == 404 and 'href="/"' in r.text
