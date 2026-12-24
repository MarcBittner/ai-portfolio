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
