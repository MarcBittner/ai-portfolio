import pytest
from fastapi.testclient import TestClient

from imgauthz import gate, pulls, review, threats
from imgauthz.api import app

client = TestClient(app)


def test_main_branch_passes():
    assert gate.run()["passed"]
    assert gate.main([]) == 0


@pytest.mark.parametrize("pr", list(pulls.PULLS))
def test_each_pull_request(pr):
    unsafe = pulls.PULLS[pr]["unsafe"]
    assert gate.run(pr)["passed"] is not unsafe
    assert gate.main(["--pr", pr]) == (1 if unsafe else 0)
    assert gate.run(pr, fixed=True)["passed"]


def test_new_route_without_a_threat_model_fails_even_before_any_request():
    failed = [t for t in gate.run("bulk-download")["tests"] if not t["passed"]]
    assert [t["route"] for t in failed] == ["bulk_download"]
    assert "no threat model entry" in failed[0]["why"]


def test_every_route_has_a_legitimate_request():
    assert all(t["must_allow"] for t in [*threats.THREATS.values(), threats.BULK_THREAT])


def test_gate_beats_diff_scan():
    e = gate.evaluate()
    assert e["gate"] == {"caught": 4, "unsafe": 4, "false_alarms": 0, "safe": 2}
    assert e["diff_scan"]["caught"] < 4 or e["diff_scan"]["false_alarms"] > 0


def test_bad_comment_is_rejected():
    assert review.check_comment("cached-download", "This looks good, safe to merge.")
    assert not review.check_comment("cached-download", "download_scene no longer checks the licence, so another customer can fetch the file.")
    r = client.post("/api/comment", json={"pr": "cached-download", "sample_bad_draft": True}).json()
    assert r["written_by"] == "template" and r["rejected_draft"]


def test_model_answers_only_count_known_ids():
    assert review.parse_threats("bola, ssrf, made-up-threat") == ["bola", "ssrf"]
    assert {"bola", "ssrf", "bfla", "audit"} <= set(review.keyword_threats(threats.SAMPLE_DESIGN))


def test_api_walk():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert not client.get("/api/gate/cached-download").json()["passed"]
    assert client.get("/api/gate/cached-download?fixed=true").json()["passed"]
    assert client.get("/api/gate/nope").status_code == 404
    assert client.post("/api/comment", json={"pr": "paged-search"}).status_code == 409
    r = client.post("/api/threat-model", json={"text": threats.SAMPLE_DESIGN}).json()
    assert r["threats"] and "Rules only" in r["note"]
