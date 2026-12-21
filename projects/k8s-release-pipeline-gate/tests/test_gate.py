from fastapi.testclient import TestClient

from relgate import api, checks, samples

client = TestClient(api.app)


def rules(artifact_fn, src):
    return {f.rule for f in artifact_fn(src)}


def test_bad_pipeline_hits_each_rule():
    assert {"CI001", "CI002", "CI003", "CI004", "CI005", "CI006", "CI007"} <= rules(checks.check_ci, samples.BAD_CI)


def test_bad_values_hit_each_rule():
    assert {"HV001", "HV002", "HV003", "HV004", "HV005", "HV006"} <= rules(checks.check_values, samples.BAD_VALUES)


def test_bad_terraform_hits_each_rule():
    assert {"TF001", "TF002", "TF003", "TF004", "TF005", "TF006", "TF007"} <= rules(checks.check_terraform, samples.BAD_TF)


def test_reviewed_release_passes_with_no_findings():
    r = checks.review(samples.GOOD_CI, samples.GOOD_VALUES, samples.GOOD_TF)
    assert r["gate"] == "pass" and r["findings"] == []
    assert not any(s["blocked"] for s in r["order"])


def test_bad_release_blocks_every_step():
    r = checks.review(samples.BAD_CI, samples.BAD_VALUES, samples.BAD_TF)
    assert r["gate"] == "block" and all(s["blocked"] for s in r["order"])


def test_finding_line_points_at_the_offending_text():
    f = next(f for f in checks.check_ci(samples.BAD_CI) if f.rule == "CI005")
    assert "docker push" in samples.BAD_CI.splitlines()[f.line - 1]


def test_api_review_round_trip():
    body = client.get("/api/samples").json()["bad"]
    r = client.post("/api/review", json=body).json()
    assert r["gate"] == "block" and r["errors"] >= 15
    assert client.get("/health").status_code == 200
