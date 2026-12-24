import subprocess
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from gatedesk.__main__ import main
from gatedesk.main import app

client = TestClient(app)
SAMPLE = client.get("/api/sample").json()


def drill(files=None, estate=None, **more):
    return client.post("/api/drill", json={"files": files or SAMPLE["files"], "estate": estate or SAMPLE["estate"], **more})


def advice(found):
    return {a["gate"]: a["decision"] for a in found["advice"]}


def test_the_sample_says_what_the_first_screen_promises():
    top = drill().json()["headline"]
    assert (top["on_paper"], top["hold"], top["gates"], top["releases"]) == (32, 13, 32, 59)


def test_the_same_line_leaks_on_github_and_holds_on_gitlab():
    line = 'trivy image --exit-code 1 --severity CRITICAL "$IMAGE" | tee trivy.txt'
    assert line in SAMPLE["files"]["claims-api"] and line in SAMPLE["files"]["quote-engine"]
    rows = {r["name"]: r["cells"]["vulnerability"]["status"] for r in drill().json()["rows"]}
    assert (rows["claims-api"], rows["quote-engine"]) == ("leaks", "holds")


def test_one_persons_hours_change_which_gates_can_be_required():
    """Jenkins needs 1 h for tests, 2 h for the vulnerability scan, 3 h for both. Only the build engineer knows it."""
    assert advice(drill().json()) == {"tests": "after", "code": "not_yet", "vulnerability": "not_yet", "approval": "after"}
    two = advice(drill(hours={"Build engineer": 2}).json())
    assert (two["tests"], two["vulnerability"], two["approval"]) == ("not_yet", "after", "after")
    three = advice(drill(hours={"Build engineer": 3}).json())
    assert (three["tests"], three["vulnerability"], three["approval"]) == ("after", "after", "after")


def test_fix_then_drill_again():
    body = {"name": "eligibility-feed", "text": SAMPLE["files"]["eligibility-feed"], "estate": SAMPLE["estate"], "gate": "tests"}
    fixed = client.post("/api/fix", json=body).json()
    assert "+    condition: and(succeeded()," in fixed["diff"]
    after = drill({**SAMPLE["files"], "eligibility-feed": fixed["text"]}).json()
    row = next(r for r in after["rows"] if r["name"] == "eligibility-feed")
    assert {c["status"] for c in row["cells"].values()} == {"holds"}
    assert after["headline"]["hold"] == 16
    assert client.post("/api/fix", json={**body, "text": fixed["text"]}).status_code == 409


def test_recording_a_reviewer_closes_the_approval_gap():
    body = {"estate": SAMPLE["estate"], "name": "member-portal", "environment": "portal-production"}
    estate = client.post("/api/reviewer", json=body).json()["estate"]
    row = next(r for r in drill(estate=estate).json()["rows"] if r["name"] == "member-portal")
    assert row["cells"]["approval"]["status"] == "holds"


def test_the_patch_applies_with_git(tmp_path):
    name = "claims-api"
    body = {"name": name, "text": SAMPLE["files"][name], "estate": SAMPLE["estate"], "gate": "vulnerability"}
    fixed = client.post("/api/fix", json=body).json()["text"]
    found = client.post("/api/patch", json={"estate": SAMPLE["estate"], "before": SAMPLE["files"], "after": {
        **SAMPLE["files"], name: fixed}}).json()["patches"]  # fmt: skip
    assert list(found) == [name]
    file = tmp_path / ".github/workflows/release.yml"
    file.parent.mkdir(parents=True)
    file.write_text(SAMPLE["files"][name])
    (tmp_path / "x.patch").write_text(found[name])
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "apply", "x.patch"], cwd=tmp_path, check=True)
    assert file.read_text() == fixed


def test_one_broken_file_does_not_hide_the_others():
    found = drill({**SAMPLE["files"], "claims-api": "on: push\njobs: ["}).json()
    assert found["rows"][0]["error"] and found["rows"][1]["cells"]
    assert "claims-api" in next(a for a in found["advice"] if a["gate"] == "tests")["refused"]


@pytest.mark.parametrize("change", [
    {"files": {}}, {"files": {"../x": "a"}}, {"files": {"a": "x" * 60_001}}, {"estate": "team: 3"}, {"hours": {"A": -1}},
    {"files": {f"f{i}": "x" for i in range(21)}}, {"hours": {"A": "NaN"}},
])  # fmt: skip
def test_wrong_input_gets_a_reason(change):
    answer = client.post("/api/drill", json={**SAMPLE, **change})
    assert answer.status_code == 422 and answer.json()["detail"]


def test_files_built_to_keep_the_drill_busy_are_stopped():
    bomb = "on: push\nx: &a [1,1,1,1,1,1,1,1,1]\n" + "".join(
        f"{chr(98 + i)}: &{chr(98 + i)} [{','.join(['*' + chr(97 + i)] * 9)}]\n" for i in range(8)) + "jobs: {}"  # fmt: skip
    assert "values" in drill({"bomb": bomb}).json()["rows"][0]["error"]
    deep = "on: push\njobs:\n  a:\n    steps:\n      - run: " + "(" * 3000
    assert drill({"deep": deep}).json()["rows"][0]["error"]


def test_two_visitors_do_not_share_anything():
    other = {**SAMPLE["files"], "claims-api": SAMPLE["files"]["claims-api"].replace("| tee trivy.txt", "")}
    with ThreadPoolExecutor(6) as pool:
        found = list(pool.map(lambda i: drill(other if i % 2 else None).json()["headline"]["hold"], range(12)))
    assert found == [13, 14] * 6


def test_command_line_ends_with_the_verdict(tmp_path, capsys):
    file = tmp_path / "release.yml"
    file.write_text(SAMPLE["files"]["claims-api"])
    assert main([str(file), "--protected", "production"]) == 1
    assert "line 36" in capsys.readouterr().out
    assert main([str(file), "--protected", "production", "--require", "tests,approval"]) == 0
    file.write_text("on: [")
    assert main([str(file)]) == 2


def test_a_deployment_is_shown_as_the_file_writes_it():
    row = next(r for r in drill().json()["rows"] if r["name"] == "eligibility-feed")
    live = row["cells"]["tests"]["routes"][0]["hops"][-1]
    assert live["state"] == "live" and live["text"] in SAMPLE["files"]["eligibility-feed"]


def test_a_pipeline_that_estate_yaml_does_not_name_says_so():
    row = drill({"mine": SAMPLE["files"]["claims-api"]}).json()["rows"][0]
    assert (row["listed"], row["releases"]) == (False, 1)


def test_what_the_tool_cannot_see_is_not_called_a_missing_change():
    text = "on: {push: {branches: [main]}}\njobs:\n  ci: {uses: org/x/.github/workflows/ci.yml@v3}\n" \
           "  deploy: {needs: ci, environment: prod, steps: [{run: helm upgrade x}]}\n"  # fmt: skip
    cell = drill({"mine": text}).json()["rows"][0]["cells"]["tests"]
    assert cell["status"] == "unknown" and "cannot see" in cell["fix"]["reason"]


def test_a_change_for_three_gates_is_named_as_a_list():
    found = drill().json()
    names = [c["gates"] for p in found["work"] for c in p["changes"] if c["pipeline"] == "eligibility-feed"]
    assert names == ["Tests, Code scan and Vulnerability scan"]


def test_the_advice_does_not_promise_that_nobody_is_refused():
    """A scan that starts to stop releases also stops on old findings, which no pipeline file shows."""
    found = drill().json()
    assert "refuses nobody" not in found["note"] + "".join(a["reason"] for a in found["advice"])
    assert "old findings" in found["note"]
