from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from waitdesk import engine
from waitdesk.main import app

SAMPLE = (Path(engine.__file__).parent / "sample.yml").read_text()
ALL = [c[0] for c in engine.CHANGES]
web = TestClient(app)


def ask(**kw):
    return web.post("/api/plan", json={"pipeline": SAMPLE, **kw})


def test_all_changes_shorten_the_release_and_keep_every_gate():
    r = ask(apply=ALL).json()
    assert r["after"]["total"] < r["before"]["total"] / 2
    assert r["gates"] == [{"job": "deploy", "before": ["lint", "security-scan", "unit-tests"],
                           "after": ["lint", "security-scan", "unit-tests"], "kept": True}]
    jobs = yaml.safe_load(r["proposed"])["jobs"]
    text = r["proposed"]
    assert "aws-access-key-id" not in text and "rollout undo deployment/tracking-api -n tracking" in text
    assert not any("image" in engine.kinds(s) for s in jobs["deploy"]["steps"])
    assert engine.job_minutes(jobs["deploy"], 0.35) < 8
    assert jobs["unit-tests"]["strategy"]["matrix"]["shard"] == [1, 2, 3, 4]


@pytest.mark.parametrize("change", ALL)
def test_each_change_alone_gives_a_readable_file_and_a_second_pass_adds_nothing(change):
    once = ask(apply=[change]).json()["proposed"]
    again = web.post("/api/plan", json={"pipeline": once, "apply": [change]}).json()
    assert again["diff"] == "" and again["proposed"] == once


def test_a_job_that_uses_another_jobs_output_is_left_waiting():
    text = SAMPLE.replace("      - run: pytest -q", "      - run: echo ${{ needs.lint.outputs.v }}\n      - run: pytest -q")
    doc = yaml.safe_load(web.post("/api/plan", json={"pipeline": text, "apply": ["parallel"]}).json()["proposed"])
    assert doc["jobs"]["unit-tests"]["needs"] == "lint"


def test_typed_minutes_move_the_total():
    base = ask().json()["before"]["total"]
    assert ask(minutes={"unit-tests": 60}).json()["before"]["total"] > base + 30


@pytest.mark.parametrize("body,word", [
    ({"pipeline": "a: [", "apply": []}, "not YAML"),
    ({"pipeline": "jobs:\n  a: {needs: b}\n  b: {needs: a}"}, "circle"),
    ({"pipeline": "a: &x 1\njobs: {j: {steps: [], env: *x}}"}, "anchors"),
    ({"pipeline": "jobs:\n  a: {needs: zz}"}, "zz"),
    ({"pipeline": SAMPLE, "cache_percent": 0}, "cache_percent"),
    ({"pipeline": SAMPLE, "minutes": {"lint": -1}}, "minutes"),
    ({"pipeline": SAMPLE, "apply": ["x"]}, "apply"),
    ({"pipeline": "jobs: {a: {steps: [{uses: x, with: 3, run: 4}]}}"}, ""),
])
def test_bad_input_is_refused_or_read_without_a_crash(body, word):
    r = web.post("/api/plan", json=body)
    assert r.status_code in (200, 422) and word in r.text


def test_the_image_tag_is_carried_over_whole():
    jobs = yaml.safe_load(ask(apply=ALL).json()["proposed"])["jobs"]
    tags = [s["with"]["tags"] for s in jobs["build"]["steps"] if "build-push" in s.get("uses", "")]
    assert tags == ["${{ vars.ECR }}/tracking:${{ github.sha }}"]
    other = SAMPLE.replace("      - run: docker build -t ${{ vars.ECR }}/tracking:${{ github.sha }} .",
                           "      - run: docker build -t ${{ vars.ECR }}/tracking:${{ github.ref_name }} .")
    r = web.post("/api/plan", json={"pipeline": other, "apply": ["reuse"]}).json()
    assert r["diff"] == ""
