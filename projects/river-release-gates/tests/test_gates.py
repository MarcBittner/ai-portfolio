import concurrent.futures
import re

import pytest
import yaml
from fastapi.testclient import TestClient

from gatedesk import gates
from gatedesk.app import SHOWN, app
from gatedesk.faults import FAULTS

client = TestClient(app)
GATE_OF = {"coverage": "coverage", "lint": "lint", "dependency": "dependencies", "image": "container",
           "credential": "secrets", "live": "sandbox"}


def run(faults=(), repaired=(), previous=None):
    reply = client.post("/api/run", json={"faults": list(faults), "repaired": list(repaired), "previous": previous})
    assert reply.status_code == 200, reply.text
    return reply.json()


def stopped(result):
    return {g["gate"]: g for g in result["gates"] if not g["passed"]}


def test_clean_tree_passes_every_gate():
    result = run()
    assert result["passed"], stopped(result)
    assert len(result["gates"]) == 7 and result["diff"] == ""


@pytest.mark.parametrize("fault", list(FAULTS))
def test_each_fault_stops_its_gate_with_file_and_line_and_its_repair_passes(fault):
    broken = run([fault])
    gates_stopped = stopped(broken)
    assert GATE_OF[fault] in gates_stopped
    first = gates_stopped[GATE_OF[fault]]["findings"][0]
    assert first["line"] >= 1 and (gates.PROJECT / "sample").joinpath(first["file"]).suffix in {".py", ".txt", ""}
    assert client.get(f"/api/run/{broken['id']}/paper.md").status_code == 409
    mended = run([fault], [fault], broken["id"])
    assert mended["passed"], stopped(mended)
    paper = client.get(f"/api/run/{mended['id']}/paper.md")
    assert paper.status_code == 200 and "attachment" in paper.headers["content-disposition"]
    assert mended["id"] in paper.text and f"Run {broken['id']} was stopped" in paper.text
    assert mended["gates"][2]["measured"] in paper.text


def test_coverage_under_the_floor_is_measured():
    percent = float(run(["coverage"])["gates"][2]["measured"].split()[0])
    assert percent < 80 < float(run()["gates"][2]["measured"].split()[0])


def test_live_feed_is_refused_at_the_calling_line():
    found = stopped(run(["live"]))["sandbox"]["findings"][0]
    source = run(["live"])["diff"]
    assert found["file"] == "hydro/feed.py" and "live-feed.example.invalid" in found["message"]
    assert "create_connection" in source


def test_two_visitors_at_once_do_not_see_each_other():
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        lint, dependency = pool.map(run, [["lint"], ["dependency"]])
    assert set(stopped(lint)) == {"lint"} and set(stopped(dependency)) == {"dependencies"}
    assert lint["id"] != dependency["id"] and "urllib3==2.6.0" not in lint["diff"]
    assert (gates.PROJECT / "sample" / "requirements.txt").read_text().count("urllib3==2.8.1") == 1


def test_only_listed_faults_and_files():
    reply = client.post("/api/run", json={"faults": ["rm -rf"]})
    assert reply.status_code == 422 and reply.json()["detail"]["field"] == "faults"
    assert client.get("/api/file", params={"name": "../../etc/passwd"}).status_code == 404
    assert all(client.get("/api/file", params={"name": name}).status_code == 200 for name in SHOWN)
    assert client.get("/api/run/nope/paper.md").status_code == 404


def test_both_pipelines_call_gates_that_exist():
    for name in ("pipelines/.gitlab-ci.yml", "pipelines/github-actions-release.yml"):
        text = (gates.PROJECT / name).read_text()
        assert yaml.safe_load(text)
        called = set(re.findall(r"gatedesk\.gates (\w+)", text))
        assert called == {"lint", "sandbox", "coverage", "secrets", "dependencies"}


def test_command_line_exit_codes(capsys):
    assert gates.main(["all"]) == 0
    assert "PASS coverage" in capsys.readouterr().out


def test_changed_terraform_file_is_caught(tmp_path):
    import shutil
    shutil.copytree(gates.PROJECT / "infra", tmp_path / "infra")
    shutil.copytree(gates.PROJECT / "reports", tmp_path / "reports")
    assert gates.terraform(tmp_path)["passed"]
    with (tmp_path / "infra" / "main.tf").open("a") as handle:
        handle.write("# edited\n")
    assert gates.terraform(tmp_path)["findings"][0]["file"] == "infra/main.tf"
