import io
import json
import re
import subprocess
import sys
import zipfile
from itertools import pairwise

import pytest
from fastapi.testclient import TestClient

from slipcheck import record
from slipcheck.app import create_app

SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path / "db.sqlite")


@pytest.fixture
def client(app):
    return TestClient(app)


def work(client, window=90):
    response = client.post("/api/work", json={"window": window})
    assert response.status_code == 200
    return response.json()


def unpack(client, folder):
    response = client.get("/api/record.zip")
    assert response.status_code == 200
    zipfile.ZipFile(io.BytesIO(response.content)).extractall(folder)
    return folder


def verify(folder):
    return subprocess.run([sys.executable, "-I", str(folder / "verify.py")], capture_output=True, text=True, cwd=folder,
                          check=False)


def test_health_and_page(client):
    assert client.get("/health").status_code == 200
    assert "Slip or repeat" in client.get("/").text


def test_nothing_is_recorded_before_the_press(client):
    start = client.get("/api/start").json()
    assert start["record"] is None and start["result"] is None
    assert client.get("/api/record.zip").status_code == 409


def test_the_press_writes_a_chain(client):
    body = work(client)
    entries = body["record"]["entries"]
    assert entries[0]["prev"] == "0" * 64
    assert all(b["prev"] == a["hash"] for a, b in pairwise(entries))
    assert entries[0]["utc"].startswith("2026-11-16T17:")
    assert entries[0]["pacific"].startswith("2026-11-16 09:")
    assert len(body["record"]["originals"]) >= 14


def test_changing_the_rule_only_adds_to_the_list(client):
    first = work(client, 90)["record"]["entries"]
    second = work(client, 30)["record"]["entries"]
    assert second[: len(first)] == first and len(second) > len(first)


def test_download_verifies_and_one_changed_byte_fails(client, tmp_path):
    work(client)
    folder = unpack(client, tmp_path / "out")
    ok = verify(folder)
    assert ok.returncode == 0, ok.stdout
    target = folder / "originals" / "mail-4.json"
    data = bytearray(target.read_bytes())
    data[20] ^= 1
    target.write_bytes(bytes(data))
    assert verify(folder).returncode == 1


def test_a_changed_or_removed_list_line_fails(client, tmp_path):
    work(client)
    folder = unpack(client, tmp_path / "out")
    path = folder / "record.json"
    doc = json.loads(path.read_text())
    doc["entries"][1]["did"] = "something else"
    path.write_text(json.dumps(doc))
    assert verify(folder).returncode == 1
    del doc["entries"][1]
    path.write_text(json.dumps(doc))
    assert verify(folder).returncode == 1


def test_no_social_security_number_anywhere(client, tmp_path):
    body = work(client)
    folder = unpack(client, tmp_path / "out")
    assert not SSN.search(json.dumps(body))
    for path in folder.rglob("*"):
        if path.is_file():
            assert not SSN.search(path.read_text())


def test_two_visitors_do_not_see_each_other(app):
    one, two = TestClient(app), TestClient(app)
    work(one)
    assert two.get("/api/start").json()["record"] is None
    work(two, 30)
    assert one.get("/api/start").json()["window"] == 90
    two.post("/api/reset")
    assert two.get("/api/start").json()["record"] is None
    assert one.get("/api/start").json()["record"]


def test_audit_and_client_lines(client):
    body = work(client)
    assert "open" in body["audit"]["answer"].lower()
    assert body["client"]["held"] is True
    assert body["client"]["answer"].startswith("HELD. Do not send No. Legal has not decided on case 1142 yet")


def test_client_answer_follows_a_legal_decision():
    for incident in (True, False):
        out = record.client_answer([{"kind": "legal_decision", "incident": incident, "date": "2026-11-20"}])
        assert out["held"] is False
        assert "Cedar" not in out["answer"]
        assert out["answer"].startswith("Yes" if incident else "No")


def test_only_three_windows(client):
    assert client.post("/api/work", json={"window": 91}).status_code == 422


def test_a_made_up_visitor_cookie_is_replaced(client):
    client.cookies.set("visitor", "../../etc")
    assert client.get("/api/start").status_code == 200


def test_case_list(client):
    body = client.get("/api/cases?window=90").json()
    assert len(body["cases"]) == 60
    assert body["score"]["coached_not_escalated"] == sum(
        c["right"] == "repeat" and c["rule"] == "slip" for c in body["cases"]
    )
