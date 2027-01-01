from fastapi.testclient import TestClient

from runpermit import app as application
from runpermit import samples

client = TestClient(application.app)


def test_health():
    assert client.get("/health").status_code == 200


def test_the_score_is_counted_from_the_forty_cases():
    start = client.get("/api/start").json()
    assert (start["score"]["right"], start["score"]["of"]) == (40, 40)
    assert len(start["samples"]) == 5


def test_refused_then_mended_then_passed():
    form = samples.SAMPLES[0]["form"]
    answer = client.post("/api/check", json=form).json()
    assert not answer["passed"] and answer["file"] is None
    while not answer["passed"]:
        form = next(r["mend"] for r in answer["refusals"] if r["mend"])
        answer = client.post("/api/check", json=form).json()
    assert answer["file"].startswith("#") and "ExecStart=" in answer["unit"] and "hosts:" in answer["playbook"]


def test_a_generator_error_is_a_refusal(monkeypatch):
    monkeypatch.setattr(application.service, "generate", lambda n, f: (None, "unsupported key"))
    answer = client.post("/api/check", json=samples.SAMPLES[3]["form"]).json()
    assert not answer["passed"] and answer["generator_error"] == "unsupported key" and answer["file"] is None


def test_a_bad_field_is_named():
    bad = {**samples.SAMPLES[0]["form"], "name": "a\nb"}
    answer = client.post("/api/check", json=bad)
    assert answer.status_code == 422 and answer.json()["field"] == "name"


def test_junk_bodies_are_refused():
    for body in (b"[1]", b"nonsense", b"{" + b" " * 20000 + b"}"):
        assert client.post("/api/check", content=body).status_code in (413, 422)


def test_the_page_is_served():
    assert "May this program run" in client.get("/").text
