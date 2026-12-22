from fastapi.testclient import TestClient

from dcreview import narrate, rules
from dcreview.api import app
from dcreview.data import RELEASES

client = TestClient(app)


def keys(release, fixed=None):
    return {f["key"] for f in rules.evaluate(release, fixed)["findings"]}


def test_seeded_defects_are_found_and_nothing_else():
    assert keys("variant-pipeline-3.2") == {
        "arch:SRS-104", "trace:SRS-103", "stale:VT-12", "review:cnv_caller", "risk:RSK-04",
        "soupver:annotation-client", "soupanom:cnv-kernel", "tool:benchmark comparer", "vuln:VULN-31", "capa:NC-58"}
    assert keys("report-portal-2.1") == {"usability:RSK-11"}
    assert keys("classifier-patch-1.4.1") == set()


def test_recording_every_fix_closes_the_release_without_touching_the_source_records():
    for release in RELEASES:
        fixed = sorted(keys(release))
        result = rules.evaluate(release, fixed)
        assert result["findings"] == []
        assert result["disposition"] == "Ready for quality approval"
        assert all(row["complete"] for row in result["matrix"])
    assert len(keys("variant-pipeline-3.2")) == 10


def test_a_single_fix_closes_only_its_finding():
    before = keys("variant-pipeline-3.2")
    assert before - keys("variant-pipeline-3.2", ["stale:VT-12"]) == {"stale:VT-12"}


def test_minor_only_is_an_observation():
    fixed = [k for k in keys("variant-pipeline-3.2") if not k.startswith("capa:")]
    assert rules.evaluate("variant-pipeline-3.2", fixed)["disposition"] == "Ready with observations"


def test_model_draft_is_rejected_when_it_overreaches(monkeypatch):
    result = rules.evaluate("variant-pipeline-3.2")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    for bad in ("The release is approved.", "Fix SRS-999 first.", "There are 42 defects."):
        monkeypatch.setattr(narrate, "_chat", lambda _p, bad=bad: bad)
        assert "rejected" in narrate.note(result)["source"]
    monkeypatch.setattr(narrate, "_chat", lambda _p: "Not ready: verify SRS-103 first.")
    assert narrate.note(result)["source"].startswith("model draft")


def test_endpoints():
    assert client.get("/health").json() == {"status": "ok"}
    assert "IEC 62304" in client.get("/").text
    packet = client.post("/api/packet", json={"release": "variant-pipeline-3.2"}).text
    assert "Not ready for release" in packet and "MISSING" in packet
    assert client.post("/api/review", json={"release": "nope"}).status_code == 404
