from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from helpers import DESIGN, run

from pathdesk.main import app

client = TestClient(app)


def post(path="analyze", **over):
    return client.post(f"/api/{path}", json={"design": DESIGN, "capture": run(1), **over})


def test_health_and_samples():
    assert client.get("/health").status_code == 200
    s = client.get("/api/samples").json()
    assert [r["key"] for r in s["runs"]] == ["run1", "run2", "run3"]
    assert "gdsio" in s["collector"]


def test_only_a_clean_run_signs_and_the_mark_follows_the_evidence():
    assert post("sign").status_code == 409
    assert "reboot" in post("sign", capture=run(2)).json()["detail"]
    signed = post("sign", capture=run(3))
    assert signed.status_code == 200
    body = signed.json()
    assert body["fingerprint"] in body["sheet"]
    assert "mlx5_1" in body["sheet"], "the exception is written down"
    assert post(capture=run(3)).json()["fingerprint"] == body["fingerprint"]
    assert post(capture=run(3) + "\n# edited").json()["fingerprint"] != body["fingerprint"]
    assert post(capture=run(3), promise=21).json()["fingerprint"] != body["fingerprint"]


@pytest.mark.parametrize("over", [
    {"design": ""}, {"design": "- a\n- b"}, {"design": "a: [1"}, {"design": DESIGN.replace("servers: 8", "servers: -1")},
    {"design": "a: &a [1]\nb: *a"}, {"design": "[" * 5000}, {"design": DESIGN.replace("mlx5_0", "a;b")},
    {"capture": ""}, {"capture": "hello"}, {"promise": -3}, {"promise": 1e9}, {"promise": "x"},
    {"design": DESIGN.replace("servers: 8", "servers: .nan")}, {"capture": None}])
def test_bad_input_gets_a_sentence(over):
    r = post(**over)
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str) and len(r.json()["detail"]) < 400


@pytest.mark.parametrize("junk", [
    "\x00\x01", "[" * 100_000, '{"a":' * 50_000, "0, zz, 1", "IoType: READ XferType: GPUD Throughput: nan GiB/sec",
    "Bus: primary=zz", "9" * 20_000, "é" * 1000])
def test_junk_in_any_section_never_breaks_the_page(junk):
    heads = [x for x in run(3).split("\n") if x.startswith("##>")]
    for h in set(heads):
        first, rest = run(3).split(h + "\n", 1)
        r = post(capture=first + h + "\n" + junk + "\n" + rest)
        assert r.status_code in (200, 422), h
        replaced = first + h + "\n" + junk + ("\n##>" + rest.split("\n##>", 1)[1] if "\n##>" in rest else "")
        r = post(capture=replaced)
        assert r.status_code == 200, h
        assert not r.json()["signable"] or h == "##> rdma link", h


def test_too_large_is_refused():
    assert post(capture="x" * 3_000_000).status_code == 413


def test_too_long_capture_says_so():
    detail = post(capture="##> date\n" + "x" * 2_000_001).json()["detail"]
    assert "too long" in detail and "missing" not in detail


def test_wrong_address_leads_back_to_the_page():
    r = client.get("/nope")
    assert r.status_code == 404
    assert 'href="/"' in r.text
    assert client.get("/api/nope").json()["detail"]


def test_two_visitors_do_not_see_each_other():
    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(lambda i: post(capture=run(1 + i % 3)).json()["signable"], range(24)))
    assert got == [i % 3 == 2 for i in range(24)]
