import time

import pytest
from fastapi.testclient import TestClient

from movecheck.main import MAX_BYTES, app
from movecheck.sample import FILES

client = TestClient(app, raise_server_exceptions=False)


def check(**change):
    return client.post("/api/check", json={"files": FILES | change})


def test_health_page_and_sample():
    assert client.get("/health").json() == {"status": "ok"}
    assert "text/html" in client.get("/").headers["content-type"]
    assert client.get("/api/sample").json()["result"]["verdict"] == "no-go"


def test_an_error_names_the_file_and_the_line():
    answer = check(webconfig="<a>\n<b></a>")
    assert answer.status_code == 422
    assert (answer.json()["file"], answer.json()["line"]) == ("webconfig", 2)


def test_a_fix_changes_only_the_copy_that_was_sent():
    first = client.post("/api/fix", json={"files": FILES, "finding": "clock"}).json()
    assert "clock" not in [f["id"] for f in first["result"]["findings"]]
    assert "clock" in [f["id"] for f in client.get("/api/sample").json()["result"]["findings"]]


def test_the_same_fix_twice_is_refused_in_plain_words():
    once = client.post("/api/fix", json={"files": FILES, "finding": "clock"}).json()["files"]
    again = client.post("/api/fix", json={"files": once, "finding": "clock"})
    assert again.status_code == 409 and "already" in again.json()["message"]


@pytest.mark.parametrize("body", [b"", b"[]", b'{"files": {"sheet": "\\ud800", "plan": ""}}', b"\xff"])
def test_a_broken_request_is_not_a_server_error(body):
    assert client.post("/api/check", content=body).status_code == 422


def test_too_much_is_refused():
    assert client.post("/api/check", content=b"x" * (MAX_BYTES + 1)).status_code == 413


JUNK = ["\x00", "a" * 200_000, "\\\\" * 50_000, "- " * 3_000, "http://a" * 20_000, "é\u2028=:;,[]{}\n" * 300]


@pytest.mark.parametrize("name", list(FILES))
@pytest.mark.parametrize("junk", JUNK)
def test_junk_in_any_box_gets_an_answer_quickly(name, junk):
    start = time.monotonic()
    answer = check(**{name: junk})
    assert answer.status_code in (200, 422), answer.text[:200]
    assert time.monotonic() - start < 5


def test_a_week_of_samples_is_read_quickly():
    calls = [f"TCP 10.20.4.10:{49152 + n % 9000} 10.20.{n % 20}.{n % 50 + 1}:443 ESTABLISHED 1" for n in range(20_000)]
    callers = [f"TCP 10.20.4.10:443 10.20.{n % 200}.{n % 250 + 1}:{n + 1024} ESTABLISHED 4" for n in range(20_000)]
    start = time.monotonic()
    assert check(connections="\n".join(["TCP 0.0.0.0:443 0.0.0.0:0 LISTENING 4", *calls, *callers])).status_code == 200
    assert time.monotonic() - start < 10


def test_the_output_of_many_servers_is_refused():
    lines = [f"TCP 10.20.4.10:50000 10.20.{n // 250}.{n % 250 + 1}:443 ESTABLISHED 1" for n in range(3_010)]
    answer = check(connections="\n".join(lines))
    assert answer.status_code == 422 and "one server" in answer.json()["message"]


def test_an_unknown_address_leads_back_to_the_start():
    page = client.get("/nope")
    assert page.status_code == 404 and '<a href="/">' in page.text
    answer = client.get("/api/nope")
    assert answer.status_code == 404 and "nothing at this address" in answer.json()["message"]
    assert client.post("/").status_code == 405
