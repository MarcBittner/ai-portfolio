import yaml
from fastapi.testclient import TestClient

from sweep.api import app
from sweep.core import Study, job_file, run, variants

client = TestClient(app)


def test_every_variant_ends_in_exactly_one_state_and_retries_recover():
    result = run(Study())
    assert result["variants"] == 120 == len(result["rows"])
    assert result["succeeded"] + sum(f["count"] for f in result["failed"]) == 120
    assert result["retried"] > 0
    assert not [f for f in result["failed"] if f["reason"] == "memory"]
    assert result["attempts"] == 120 + result["retried"]


def test_without_retries_memory_failures_stay_failed():
    failed = {f["reason"] for f in run(Study(retries=0))["failed"]}
    assert "memory" in failed


def test_bad_geometry_is_never_retried():
    result = run(Study(cell_min=5, cell_max=5, cell_steps=1, wall_min=2, wall_max=2, wall_steps=1, retries=5))
    assert result["attempts"] == 1
    assert result["failed"][0]["reason"] == "geometry"


def test_concurrency_respects_seats():
    result = run(Study(workers=40, seats=7))
    assert result["peak"] == 7
    assert result["minutes"] > run(Study(workers=40, seats=40))["minutes"]


def test_controlled_study_never_goes_to_commercial_cloud():
    study = Study(place="cloud", data="controlled")
    assert run(study)["blocked"]
    assert "kind: Job" not in job_file(study)["text"]
    body = client.post("/api/sweep", json={"study": study.model_dump()}).json()
    assert [p["place"] for p in body["places"] if p["blocked"]] == ["Cloud Kubernetes (commercial region)"]


def test_second_run_only_does_what_did_not_succeed():
    first = Study(retries=0)
    before = run(first)
    after = run(Study(retries=3), previous=[first])
    assert after["reused"] == before["succeeded"]
    assert after["ran"] == 120 - before["succeeded"]
    assert after["succeeded"] > before["succeeded"]


def test_job_files_match_the_study():
    job = yaml.safe_load(job_file(Study(place="cloud"))["text"])
    assert job["spec"]["completions"] == len(variants(Study()))
    assert job["spec"]["parallelism"] == 24
    assert job["spec"]["backoffLimitPerIndex"] == 2
    assert "--array=0-119%24" in job_file(Study())["text"]


def test_wrong_input_names_the_field():
    bad = client.post("/api/sweep", json={"study": {"workers": 0}})
    assert bad.status_code == 422 and bad.json()["detail"].startswith("workers:")
    swapped = client.post("/api/sweep", json={"study": {"cell_min": 20, "cell_max": 6}})
    assert "cell_min" in swapped.json()["detail"]
    assert client.get("/").status_code == 200
