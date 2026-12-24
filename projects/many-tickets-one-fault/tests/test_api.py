import random
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from faultdesk.main import app

client = TestClient(app)
QUICK = {"target": "core-sw1", "text": "int gi1/0/2\n sw trunk allowed vlan 20"}
GOOD = {"target": "core-sw1", "text": "int gi1/0/2\n sw trunk allowed vlan add 20"}


def test_the_guided_path(files):
    assert client.get("/health").status_code == 200
    assert client.get("/api/sample").json()["files"] == files
    assert client.post("/api/rehearse", json={"files": files, "proposal": QUICK}).json()["verdict"] == "refused"
    # The server refuses too, not only the button.
    no = client.post("/api/apply", json={"files": files, "proposal": QUICK})
    assert no.status_code == 409 and "break" in no.json()["detail"]
    after = client.post("/api/apply", json={"files": files, "proposal": GOOD}).json()
    assert [f["letter"] for f in after["faults"]] == ["B", "C", "D", "E"]
    # Undo is the same question without the change.
    assert len(client.post("/api/triage", json={"files": files}).json()["faults"]) == 5


def test_two_visitors_do_not_see_each_other(files):
    def ask(n):
        body = {"files": files, "changes": [GOOD] if n % 2 else []}
        return n % 2, len(client.post("/api/triage", json=body).json()["faults"])
    with ThreadPoolExecutor(8) as pool:
        assert set(pool.map(ask, range(16))) == {(0, 5), (1, 4)}


@pytest.mark.parametrize("body, status", [
    ({}, 422), ({"files": {}}, 422), ({"files": {"a.txt": "hello"}}, 422), ({"files": {"a": 1}}, 422),
    ({"files": {"a": "x" * 2_100_000}}, 413),
])
def test_wrong_input_gets_an_answer(body, status):
    r = client.post("/api/triage", json=body)
    assert r.status_code == status and r.json()["detail"]


@pytest.mark.parametrize("proposal", [
    {"target": "NOPE", "text": "vlan 20"}, {"target": "DHCP", "text": "Set-DhcpServerv4Scope -ScopeId"},
    {"target": "DHCP", "text": "Remove-Item C:"}, {"target": "CORE-SW1", "text": ""}, {"target": "CORE-SW1", "text": "no"},
])
def test_a_wrong_change_is_never_applied(files, proposal):
    assert client.post("/api/apply", json={"files": files, "proposal": proposal}).status_code == 409


def test_damaged_files_never_crash_the_app(files):
    rng = random.Random(4)
    for _ in range(120):
        name = rng.choice(list(files))
        lines = files[name].split("\n")
        for _ in range(rng.randint(1, 4)):
            at = rng.randrange(len(lines))
            words = lines[at].split(" ")
            words[rng.randrange(len(words))] = rng.choice(["", "x", "-1", "999999", "any", "host", "Gi1/0/99", '"', "no", ","])
            lines[at] = rng.choice([" ".join(words), "", lines[rng.randrange(len(lines))]])
        r = client.post("/api/triage", json={"files": files | {name: "\n".join(lines)}, "changes": rng.choice([[], [GOOD]])})
        assert r.status_code in (200, 409, 422), r.text
